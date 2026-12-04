# -*- coding: utf-8 -*-
"""
Halo — FFmpeg Engine (video / audio)
====================================
Real re-encoding via FFmpeg, with:
  * binary resolution: bundled tools/ffmpeg first, system PATH second
  * live progress: FFmpeg's -progress stream parsed into 0..100 percent
  * cancellation: a caller-supplied predicate checked while running;
    when it fires, FFmpeg is terminated and the partial file removed
  * honest errors: the tail of FFmpeg's own log, translated into a
    ConversionError the UI can show

Deadlock note (the "stuck at 99%" bug): FFmpeg's log goes to stderr.
An earlier version piped stderr but never read it while encoding;
once the log outgrew the pipe buffer (~4 KB on Windows — a libx264
encode logs almost exactly that much), FFmpeg blocked mid-write with
the output file already complete, the process never exited and the
job sat at 99% forever. stderr now goes to a temporary file, which
cannot fill up, and is only read back after the process has ended
(for the error tail). Progress lines are consumed by a reader thread
so cancellation stays responsive even while FFmpeg is finalizing.

Codec choices favour compatibility and sane speed: H.264+AAC for
MP4/MKV/MOV (veryfast preset), VP9+Opus for WebM (cpu-used + row-mt),
two-pass palette GIF (fps 15, width 480), LAME/FLAC/Vorbis/AAC audio.
"""

import os
import queue
import re
import subprocess
import tempfile
import threading

from .base import ConversionError, output_path_for

_VIDEO_ARGS = {
    ".mp4":  ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
              "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart"],
    ".mkv":  ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
              "-c:a", "aac", "-b:a", "160k"],
    ".mov":  ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
              "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart"],
    ".webm": ["-c:v", "libvpx-vp9", "-deadline", "good", "-cpu-used", "4",
              "-row-mt", "1", "-b:v", "0", "-crf", "32",
              "-c:a", "libopus", "-b:a", "128k"],
    ".avi":  ["-c:v", "mpeg4", "-q:v", "3", "-c:a", "libmp3lame",
              "-b:a", "160k"],
    ".wmv":  ["-c:v", "wmv2", "-q:v", "3", "-c:a", "wmav2",
              "-b:a", "160k"],
    ".flv":  ["-c:v", "flv", "-q:v", "3", "-c:a", "libmp3lame",
              "-b:a", "160k"],
    ".mpg":  ["-c:v", "mpeg2video", "-q:v", "3", "-c:a", "mp2",
              "-b:a", "192k"],
    ".m4v":  ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
              "-c:a", "aac", "-b:a", "160k"],
    ".3gp":  ["-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
              "-profile:v", "baseline", "-level", "3.0",
              "-c:a", "aac", "-b:a", "96k"],
    ".ts":   ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
              "-c:a", "aac", "-b:a", "160k", "-f", "mpegts"],
}
_AUDIO_ARGS = {
    ".mp3":  ["-c:a", "libmp3lame", "-b:a", "192k"],
    ".wav":  ["-c:a", "pcm_s16le"],
    ".flac": ["-c:a", "flac"],
    ".ogg":  ["-c:a", "libvorbis", "-b:a", "160k"],
    ".m4a":  ["-c:a", "aac", "-b:a", "192k"],
    ".aac":  ["-c:a", "aac", "-b:a", "192k"],
    ".opus": ["-c:a", "libopus", "-b:a", "128k"],
    ".wma":  ["-c:a", "wmav2", "-b:a", "160k"],
    ".aiff": ["-c:a", "pcm_s16be"],
    # AMR-NB is 8 kHz mono by definition — FFmpeg's encoder refuses
    # anything else, so resample as part of the route.
    ".amr":  ["-c:a", "libopencore_amrnb", "-ar", "8000", "-ac", "1",
              "-b:a", "12.2k"],
}
_AUDIO_TARGETS = set(_AUDIO_ARGS)

# Subtitle files convert stream-only: pick the codec matching the
# target container (text is re-wrapped, timing preserved).
_SUBTITLE_CODECS = {".srt": "subrip", ".vtt": "webvtt", ".ass": "ass"}

_GIF_FPS = 15
_GIF_WIDTH = 480
_GIF_FILTER = "fps=%d,scale=%d:-1:flags=lanczos" % (_GIF_FPS, _GIF_WIDTH)


def find_ffmpeg():
    """Portable tools/ffmpeg first (any depth), system PATH second."""
    from .. import tools
    found = tools.find_ffmpeg()
    if found:
        return found
    raise ConversionError(
        "FFmpeg not found: no ffmpeg binary in Halo's tools folder "
        "and none on the system PATH. Run setup.bat in the Halo "
        "folder once (it downloads FFmpeg into tools\\ffmpeg), "
        "then try again.")


def _probe_media(ffmpeg, src):
    """One banner probe (no ffprobe needed, so a single bundled
    binary is enough) returning
    (duration_seconds, sample_rate, has_audio_stream)."""
    proc = subprocess.run([ffmpeg, "-i", src], capture_output=True,
                          text=True, encoding="utf-8", errors="replace")
    text = proc.stderr or ""
    duration = None
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", text)
    if m:
        duration = (int(m.group(1)) * 3600 + int(m.group(2)) * 60
                    + float(m.group(3)))
    rate = None
    m = re.search(r"Audio:.*?(\d+)\s*Hz", text)
    if m:
        rate = int(m.group(1))
    has_audio = re.search(r"Stream #\d+:\d+[^:]*: Audio:", text) \
        is not None
    return duration, rate, has_audio


def _probe_duration(ffmpeg, src):
    return _probe_media(ffmpeg, src)[0]


def _probe_sample_rate(ffmpeg, src):
    return _probe_media(ffmpeg, src)[1]


def _stderr_tail(err_file, lines=3):
    """The last few lines of FFmpeg's log, joined — the single last
    line alone ("Error opening output files: Invalid argument") hides
    the actual reason, which FFmpeg prints just above it."""
    try:
        err_file.seek(0)
        text = err_file.read().decode("utf-8", errors="replace")
        rows = [r for r in text.strip().splitlines() if r.strip()]
        return " — ".join(rows[-lines:]) if rows else ""
    except Exception:
        return ""


def _run(ffmpeg, args, duration, progress_cb, should_cancel):
    """Run one FFmpeg command to completion.

    Returns (returncode, stderr_tail). Raises ConversionError when the
    caller's cancel predicate fires (process terminated first).
    """
    err_file = tempfile.TemporaryFile(prefix="halo-ffmpeg-")
    proc = subprocess.Popen(
        [ffmpeg, "-hide_banner", "-nostdin", "-y"] + args,
        stdout=subprocess.PIPE, stderr=err_file,
        text=True, encoding="utf-8", errors="replace")
    lines = queue.Queue()

    def _reader():
        try:
            for line in proc.stdout:
                lines.put(line)
        except Exception:
            pass
        lines.put(None)  # EOF sentinel

    threading.Thread(target=_reader, daemon=True).start()
    cancelled = False
    try:
        while True:
            if should_cancel and should_cancel():
                cancelled = True
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                break
            try:
                line = lines.get(timeout=0.1)
            except queue.Empty:
                if proc.poll() is not None and lines.empty():
                    break
                continue
            if line is None:
                break
            if progress_cb and duration and line.startswith("out_time_ms="):
                try:
                    done_s = int(line.split("=", 1)[1].strip()) / 1_000_000
                    progress_cb(min(99, int(done_s / duration * 100)))
                except ValueError:
                    pass
            elif progress_cb and line.strip() == "progress=end":
                progress_cb(100)
        proc.wait()
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
    tail = _stderr_tail(err_file)
    err_file.close()
    if cancelled:
        raise ConversionError("Conversion cancelled.")
    return proc.returncode, tail


def convert(src, target_ext, out_dir=None, progress_cb=None,
            should_cancel=None):
    """Convert one file. progress_cb(percent:int) is called as FFmpeg
    reports progress; should_cancel() -> True aborts the conversion."""
    target_ext = target_ext.lower()
    if not os.path.isfile(src):
        raise ConversionError("File not found: %s" % src)
    ffmpeg = find_ffmpeg()
    dst = output_path_for(src, target_ext, out_dir)

    if target_ext in _SUBTITLE_CODECS:
        from .. import detector
        if detector.detect(src) in _SUBTITLE_CODECS:
            rc, tail = _run(ffmpeg,
                            ["-i", src, "-c:s",
                             _SUBTITLE_CODECS[target_ext], dst],
                            None, progress_cb, should_cancel)
            if rc != 0 or not os.path.isfile(dst) \
                    or os.path.getsize(dst) == 0:
                _remove_quietly(dst)
                raise ConversionError(
                    "FFmpeg could not convert this subtitle file.%s"
                    % (" (%s)" % tail if tail else ""))
            if progress_cb:
                progress_cb(100)
            return dst

    duration, _rate, has_audio = _probe_media(ffmpeg, src)
    if target_ext in _AUDIO_TARGETS and not has_audio:
        # Extracting sound from a file with no audio track (a silent
        # video) fails inside FFmpeg with the cryptic "Output file
        # does not contain any stream / Error opening output files:
        # Invalid argument" — say what is actually wrong instead.
        raise ConversionError(
            "This file has no audio track — there is no sound to "
            "extract from it.")
    progress_args = ["-progress", "pipe:1", "-nostats"]

    try:
        if target_ext == ".gif":
            rc, tail = _convert_gif(ffmpeg, src, dst, duration,
                                    progress_args, progress_cb,
                                    should_cancel)
        elif target_ext in _AUDIO_TARGETS:
            args = list(_AUDIO_ARGS[target_ext])
            if target_ext == ".ogg":
                # libvorbis refuses sample rates below ~11 kHz
                # (an AMR file is 8 kHz) — resample those up.
                rate = _probe_sample_rate(ffmpeg, src)
                if rate and rate < 11025:
                    args += ["-ar", "44100"]
            rc, tail = _run(ffmpeg,
                            ["-i", src] + progress_args + ["-vn"]
                            + args + [dst],
                            duration, progress_cb, should_cancel)
        elif target_ext in _VIDEO_ARGS:
            rc, tail = _run(ffmpeg,
                            ["-i", src] + progress_args
                            + _VIDEO_ARGS[target_ext] + [dst],
                            duration, progress_cb, should_cancel)
        else:
            raise ConversionError(
                "FFmpeg engine cannot write %s" % target_ext)
    except ConversionError:
        _remove_quietly(dst)
        raise

    if rc != 0 or not os.path.isfile(dst) or os.path.getsize(dst) == 0:
        _remove_quietly(dst)
        if target_ext in _AUDIO_TARGETS \
                and "does not contain any stream" in tail:
            # Backstop for the no-audio-track case (see the probe
            # check above) if a future FFmpeg phrases it differently
            # in the banner but keeps this line in the log.
            raise ConversionError(
                "This file has no audio track — there is no sound to "
                "extract from it.")
        raise ConversionError(
            "FFmpeg could not convert this file.%s"
            % (" (%s)" % tail if tail else ""))
    if progress_cb:
        progress_cb(100)
    return dst


def _convert_gif(ffmpeg, src, dst, duration, progress_args, progress_cb,
                 should_cancel):
    """Two-pass palette GIF: a generated 256-colour palette avoids the
    blocky dithering of FFmpeg's default generic palette."""
    with tempfile.TemporaryDirectory(prefix="halo-gif-") as tmp:
        palette = os.path.join(tmp, "palette.png")
        rc, tail = _run(ffmpeg,
                        ["-i", src, "-vf",
                         _GIF_FILTER + ",palettegen=max_colors=256",
                         palette],
                        None, None, should_cancel)
        if rc != 0 or not os.path.isfile(palette):
            return rc, tail
        return _run(ffmpeg,
                    ["-i", src, "-i", palette] + progress_args
                    + ["-filter_complex",
                       "[0:v]" + _GIF_FILTER + "[x];"
                       "[x][1:v]paletteuse=dither=bayer:bayer_scale=5",
                       "-loop", "0", dst],
                    duration, progress_cb, should_cancel)


def _remove_quietly(path):
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass
