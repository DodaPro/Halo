# -*- coding: utf-8 -*-
"""
Halo — Job Queue
================
A small thread-based conversion queue, deliberately free of any Qt
code so it can be unit-tested headlessly and reused by the main
window, the radial widget, and the right-click integration alike.

Jobs run one at a time (FFmpeg and the document engines are CPU-hungry;
parallel conversions would fight over the disk). Every job carries its
own progress and cancellation state, and notifies listeners through a
single on_change callback the UI subscribes to.
"""

import itertools
import os
import threading

from .convert import convert_file
from .engines.base import ConversionError

QUEUED, RUNNING, DONE, FAILED, CANCELLED = (
    "queued", "running", "done", "failed", "cancelled")


class Job:
    _ids = itertools.count(1)

    def __init__(self, src, target_ext, out_dir=None):
        self.id = next(Job._ids)
        self.src = src
        self.target_ext = target_ext.lower()
        self.out_dir = out_dir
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
    def __init__(self, on_change=None):
        self.jobs = []
        self.on_change = on_change or (lambda job: None)
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._worker = threading.Thread(target=self._run, daemon=True,
                                        name="halo-jobs")
        self._worker.start()

    # -- public API ----------------------------------------------------
    def add(self, src, target_ext, out_dir=None):
        job = Job(src, target_ext, out_dir)
        with self._lock:
            self.jobs.append(job)
        self._emit(job)
        self._wake.set()
        return job

    def add_many(self, paths, target_ext, out_dir=None):
        return [self.add(p, target_ext, out_dir) for p in paths]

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
        with self._lock:
            for job in self.jobs:
                if job.status == QUEUED and not job.cancelled:
                    return job
        return None

    def _run(self):
        while True:
            job = self._next()
            if job is None:
                self._wake.wait(timeout=1.0)
                self._wake.clear()
                continue
            job.status = RUNNING
            self._emit(job)

            def _progress(pct, _job=job):
                _job.progress = pct
                self._emit(_job)

            try:
                job.output = convert_file(
                    job.src, job.target_ext, out_dir=job.out_dir,
                    progress_cb=_progress,
                    should_cancel=lambda: job.cancelled)
                job.progress = 100
                job.status = DONE
            except ConversionError as exc:
                if job.cancelled or "cancel" in str(exc).lower():
                    job.status = CANCELLED
                else:
                    job.status = FAILED
                    job.error = str(exc)
            except Exception as exc:  # never let the worker thread die
                job.status = FAILED
                job.error = "Unexpected error: %s" % exc
            self._emit(job)
