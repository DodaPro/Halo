# -*- coding: utf-8 -*-
"""
Halo — Job Queue
================
A small thread-based conversion queue, deliberately free of any Qt
code so it can be unit-tested headlessly and reused by the main
window, the radial widget, and the right-click integration alike.

Jobs run in parallel on a small worker pool (default 3): media and
PDF conversions are "heavy", everything else is "light". Workers pick
the oldest queued job — except that a queued light job may jump ahead
when every running job is heavy, so converting one picture never has
to wait for a long video encode to finish first. Every job carries
its own progress and cancellation state, and notifies listeners
through a single on_change callback the UI subscribes to.
"""

import itertools
import os
import threading

from .convert import convert_file
from .engines.base import ConversionError

QUEUED, RUNNING, DONE, FAILED, CANCELLED = (
    "queued", "running", "done", "failed", "cancelled")

MAX_WORKERS = 3

_HEAVY_EXTS = {
    ".mp4", ".mkv", ".mov", ".avi", ".webm", ".mp3", ".wav", ".flac",
    ".ogg", ".m4a", ".pdf",
}


def _weight(src, target_ext):
    if os.path.splitext(src)[1].lower() in _HEAVY_EXTS \
            or target_ext.lower() in _HEAVY_EXTS:
        return "heavy"
    return "light"


class Job:
    _ids = itertools.count(1)

    def __init__(self, src, target_ext, out_dir=None, options=None):
        self.id = next(Job._ids)
        self.src = src
        self.target_ext = target_ext.lower()
        self.out_dir = out_dir
        self.options = options or {}
        self.weight = _weight(src, self.target_ext)
        self.status = QUEUED
        self.progress = 0            # 0..100
        self.output = None           # path (or list of paths)
        self.error = None            # user-readable message
        self._cancel = threading.Event()

    def cancel(self):
        self._cancel.set()

    @property
    def cancelled(self):
        return self._cancel.is_set()

    def label(self):
        return "%s -> %s" % (os.path.basename(self.src),
                             self.target_ext.upper().lstrip("."))

    def __repr__(self):
        return "<Job #%d %s %s>" % (self.id, self.label(), self.status)


class JobQueue:
    def __init__(self, on_change=None, max_workers=MAX_WORKERS):
        self.jobs = []
        self.on_change = on_change or (lambda job: None)
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._workers = []
        for i in range(max(1, max_workers)):
            worker = threading.Thread(target=self._run, daemon=True,
                                      name="halo-jobs-%d" % i)
            worker.start()
            self._workers.append(worker)

    # -- public API ----------------------------------------------------
    def add(self, src, target_ext, out_dir=None, options=None):
        job = Job(src, target_ext, out_dir, options=options)
        with self._lock:
            self.jobs.append(job)
        self._emit(job)
        self._wake.set()
        return job

    def add_many(self, paths, target_ext, out_dir=None, options=None):
        return [self.add(p, target_ext, out_dir, options=options)
                for p in paths]

    def cancel(self, job_id):
        for job in self.jobs:
            if job.id == job_id:
                job.cancel()
                if job.status == QUEUED:
                    job.status = CANCELLED
                    self._emit(job)
                return job
        return None

    def clear_finished(self):
        with self._lock:
            self.jobs = [j for j in self.jobs
                         if j.status in (QUEUED, RUNNING)]

    # -- internals -----------------------------------------------------
    def _emit(self, job):
        try:
            self.on_change(job)
        except Exception:
            pass  # a broken UI listener must never kill the queue

    def _next(self):
        """Oldest queued job — but a light job jumps the queue when
        everything currently running is heavy. The chosen job is
        claimed (marked RUNNING) under the lock so two workers can
        never pick the same job."""
        with self._lock:
            queued = [j for j in self.jobs
                      if j.status == QUEUED and not j.cancelled]
            if not queued:
                return None
            running = [j for j in self.jobs if j.status == RUNNING]
            chosen = queued[0]
            if running and all(j.weight == "heavy" for j in running):
                for job in queued:
                    if job.weight == "light":
                        chosen = job
                        break
            chosen.status = RUNNING
            return chosen

    def _run(self):
        while True:
            job = self._next()
            if job is None:
                self._wake.wait(timeout=0.5)
                self._wake.clear()
                continue
            self._emit(job)  # status already RUNNING (claimed in _next)

            def _progress(pct, _job=job):
                _job.progress = pct
                self._emit(_job)

            try:
                job.output = convert_file(
                    job.src, job.target_ext, out_dir=job.out_dir,
                    progress_cb=_progress,
                    should_cancel=lambda: job.cancelled,
                    options=job.options)
                job.progress = 100
                job.status = DONE
            except ConversionError as exc:
                if job.cancelled or "cancel" in str(exc).lower():
                    job.status = CANCELLED
                else:
                    job.status = FAILED
                    job.error = str(exc)
            except Exception as exc:  # never let a worker thread die
                job.status = FAILED
                job.error = "Unexpected error: %s" % exc
            self._emit(job)
