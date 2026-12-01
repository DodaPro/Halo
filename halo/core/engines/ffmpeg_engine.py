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

Codec choices favour compatibility: H.264+AAC for MP4/MKV/MOV,
VP9+Opus for WebM, palette GIF at a sane size, LAME/FLAC/Vorbis/AAC
for audio targets.
"""

import os
import re
import shutil
import subprocess
import sys

from .base import ConversionError, output_path_for

_VIDEO_ARGS = {
    ".mp4":  ["-c:v", "libx264", "-preset", "medium", "-crf", "20",
              "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart"],
    ".mkv":  ["-c:v", "libx264", "-preset", "medium", "-crf", "20",
              "-c:a", "aac", "-b:a", "160k"],
    ".mov":  ["-c:v", "libx264", "-preset", "medium", "-crf", "20",
              "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart"],
    ".webm": ["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "32",
              "-c:a", "libopus", "-b:a", "128k"],
    ".avi":  ["-c:v", "mpeg4", "-q:v", "3", "-c:a", "libmp3lame",
              "-b:a", "160k"],
}
_AUDIO_ARGS = {
    ".mp3":  ["-c:a", "libmp3lame", "-b:a", "192k"],
    ".wav":  ["-c:a", "pcm_s16le"],
    ".flac": ["-c:a", "flac"],
    ".ogg":  ["-c:a", "libvorbis", "-b:a", "160k"],
    ".m4a":  ["-c:a", "aac", "-b:a", "192k"],
}
_AUDIO_TARGETS = set(_AUDIO_ARGS)


def find_ffmpeg():
    """Bundled binary first (tools/ffmpeg next to the app), PATH second."""
    here = os.path.dirname(os.path.abspath(__file__))
    app_root = os.path.abspath(os.path.join(here, "..", "..", ".."))
    exe = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    bundled = os.path.join(app_root, "tools", "ffmpeg", exe)
    if os.path.isfile(bundled):
        return bundled
    found = shutil.which("ffmpeg")
    if found:
        return found
    raise ConversionError(
        "FFmpeg was not found. It normally ships inside Halo — "
        "please reinstall, or add FFmpeg to your PATH.")


def _probe_duration(ffmpeg, src):
    """Duration in seconds via FFmpeg's own banner (no ffprobe needed,
    so a single bundled binary is enough)."""
    proc = subprocess.run([ffmpeg, "-i", src], capture_output=True,
                          text=True, encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", proc.stderr or "")
    if not m:
        return None
    h, mnt, s = int(m.group(1)), int(m.group(2)), float(m.group(3))
    return h * 3600 + mnt * 60 + s


def _build_args(src, target_ext, dst):
    if target_ext == ".gif":
        return ["-vf", "fps=12,scale=480:-1:flags=lanczos", "-loop", "0",
                dst]
    if target_ext in _AUDIO_TARGETS:
        return ["-vn"] + _AUDIO_ARGS[target_ext] + [dst]
    if target_ext in _VIDEO_ARGS:
        return _VIDEO_ARGS[target_ext] + [dst]
    raise ConversionError("FFmpeg engine cannot write %s" % target_ext)


def convert(src, target_ext, out_dir=None, progress_cb=None,
            should_cancel=None):
    """Convert one file. progress_cb(percent:int) is called as FFmpeg
    reports progress; should_cancel() -> True aborts the conversion."""
    target_ext = target_ext.lower()
    if not os.path.isfile(src):
        raise ConversionError("File not found: %s" % src)
    ffmpeg = find_ffmpeg()
    dst = output_path_for(src, target_ext, out_dir)
    duration = _probe_duration(ffmpeg, src)

    cmd = [ffmpeg, "-hide_banner", "-nostdin", "-y", "-i", src,
           "-progress", "pipe:1", "-nostats"]
    cmd += _build_args(src, target_ext, dst)

    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True,
                            encoding="utf-8", errors="replace")
    cancelled = False
    try:
        for line in proc.stdout:
            if should_cancel and should_cancel():
                cancelled = True
                proc.terminate()
                break
            if progress_cb and duration and line.startswith("out_time_ms="):
                try:
                    done_s = int(line.split("=", 1)[1].strip()) / 1_000_000
                    progress_cb(min(99, int(done_s / duration * 100)))
                except ValueError:
                    pass
        proc.wait()
    finally:
        if proc.poll() is None:
            proc.kill()

    if cancelled:
        _remove_quietly(dst)
        raise ConversionError("Conversion cancelled.")
    if proc.returncode != 0 or not os.path.isfile(dst) \
            or os.path.getsize(dst) == 0:
        tail = ""
        try:
            tail = (proc.stderr.read() or "").strip().splitlines()[-1]
        except Exception:
            pass
        _remove_quietly(dst)
        raise ConversionError(
            "FFmpeg could not convert this file.%s" %
            (" (%s)" % tail if tail else ""))
    if progress_cb:
        progress_cb(100)
    return dst


def _remove_quietly(path):
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass
