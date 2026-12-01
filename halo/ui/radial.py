# -*- coding: utf-8 -*-
"""
Halo — Radial Overlay + Controller (the signature interaction)
==============================================================
Production version of the Phase 0 prototype, wired to the real app:

  * Segments come from the format REGISTRY (via the content detector),
    never from a private table — the circle and the main window always
    offer exactly the same conversions.
  * The overlay is a real OLE drop target that FORCES the Copy effect:
    with ALT held Windows proposes LINK, with SHIFT it proposes MOVE —
    accepting MOVE from Explorer would delete the original. Copy keeps
    originals untouchable, always (locked product rule).
  * A drop calls on_drop(files, target_ext) — the main window turns it
    into real conversion jobs on the shared JobQueue.
  * Show/hide is driven by polling halo.core.hooks.STATE from a QTimer
    (the hooks themselves never touch the GUI).
"""

import math
import os
import time

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from ..core import detector, hooks, registry

OVERLAY_SIZE = 300          # px, square window
INNER_R = 46                # center circle radius
OUTER_R = 148               # ring outer radius
GENERIC_LABELS = ["PDF", "DOCX", "TXT", "?"]


class RadialOverlay(QWidget):
    """Transparent, always-on-top circle that is a real OLE drop target."""

    def __init__(self, on_drop):
        super().__init__(None,
                         Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                         Qt.Tool | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAcceptDrops(True)
        self.resize(OVERLAY_SIZE, OVERLAY_SIZE)
        self.on_drop = on_drop          # callable(files, target_ext|None)
        self.targets = []               # ['.pdf', ...] parallel to labels
        self.labels = list(GENERIC_LABELS)
        self.source_ext = None
        self.hover_index = -1
        self.drop_completed_at = 0.0

    def reset(self):
        self.targets = []
        self.labels = list(GENERIC_LABELS)
        self.source_ext = None
        self.hover_index = -1
        self.update()

    # -- segment geometry --------------------------------------------------
    def _segment_at(self, pos):
        c = QPointF(OVERLAY_SIZE / 2, OVERLAY_SIZE / 2)
        d = math.hypot(pos.x() - c.x(), pos.y() - c.y())
        if d < INNER_R or d > OUTER_R or not self.labels:
            return -1
        ang = (math.degrees(math.atan2(-(pos.y() - c.y()),
                                       pos.x() - c.x())) + 360) % 360
        step = 360.0 / len(self.labels)
        return int(((90 - ang) % 360 + step / 2) // step) % len(self.labels)

    # -- painting ------------------------------------------------------------
    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        c = QPointF(OVERLAY_SIZE / 2, OVERLAY_SIZE / 2)
        n = len(self.labels)
        if n:
            step = 360.0 / n
            p.setFont(QFont("Segoe UI", 11, QFont.Bold))
            for i, label in enumerate(self.labels):
                start = 90 - step * i - step / 2
                path = QPainterPath()
                path.moveTo(c)
                path.arcTo(QRectF(c.x() - OUTER_R, c.y() - OUTER_R,
                                  OUTER_R * 2, OUTER_R * 2), start, step)
                path.closeSubpath()
                fill = (QColor(66, 217, 245, 235) if i == self.hover_index
                        else QColor(16, 32, 48, 225))
                p.setPen(QPen(QColor(66, 217, 245, 160), 1.5))
                p.setBrush(fill)
                p.drawPath(path)
                mid = math.radians(start + step / 2)
                tx = c.x() + (INNER_R + OUTER_R) / 2 * math.cos(mid)
                ty = c.y() - (INNER_R + OUTER_R) / 2 * math.sin(mid)
                p.setPen(QColor(10, 20, 30) if i == self.hover_index
                         else QColor(235, 248, 250))
                p.drawText(QRectF(tx - 40, ty - 12, 80, 24),
                           Qt.AlignCenter, label)
        p.setPen(QPen(QColor(66, 217, 245, 200), 1.5))
        p.setBrush(QColor(10, 22, 34, 235))
        p.drawEllipse(c, INNER_R, INNER_R)
        p.setPen(QColor(235, 248, 250))
        p.setFont(QFont("Segoe UI", 10, QFont.Bold))
        center = (self.source_ext.upper().lstrip(".")
                  if self.source_ext else "HALO")
        p.drawText(QRectF(c.x() - INNER_R, c.y() - 22, INNER_R * 2, 24),
                   Qt.AlignCenter, center)
        p.setFont(QFont("Segoe UI", 7))
        p.setPen(QColor(170, 205, 215))
        sub = "drop on a format" if self.targets else "HALO"
        p.drawText(QRectF(c.x() - INNER_R, c.y() + 2, INNER_R * 2, 16),
                   Qt.AlignCenter, sub)

    # -- drag & drop (the OLE drop target) -----------------------------------
    def dragEnterEvent(self, event):
        md = event.mimeData()
        urls = [u.toLocalFile() for u in md.urls() if u.isLocalFile()]
        if urls:
            ext = detector.detect(urls[0])
            self.source_ext = ext
            pairs = registry.targets_for(ext) if ext else []
            self.targets = [t for t, _e in pairs]
            self.labels = [t.upper().lstrip(".") for t in self.targets]
            self.update()
        if md.hasUrls():
            # Force COPY — never LINK (ALT) or MOVE (SHIFT).
            event.setDropAction(Qt.CopyAction)
            event.accept()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        idx = self._segment_at(event.position().toPoint())
        if idx != self.hover_index:
            self.hover_index = idx
            self.update()
        if event.mimeData().hasUrls():
            event.setDropAction(Qt.CopyAction)
            event.accept()

    def dragLeaveEvent(self, _event):
        self.hover_index = -1
        self.hide()

    def dropEvent(self, event):
        md = event.mimeData()
        urls = [u.toLocalFile() for u in md.urls() if u.isLocalFile()]
        idx = self._segment_at(event.position().toPoint())
        target = self.targets[idx] if 0 <= idx < len(self.targets) else None
        self.drop_completed_at = time.time()
        if urls:
            event.setDropAction(Qt.CopyAction)
            event.accept()
            self.on_drop(urls, target)
        self.hide()


class RadialController(QObject):
    """Polls the hook state and shows/hides the overlay; turns drops
    into conversion requests via the on_convert callback."""

    def __init__(self, parent, settings, on_convert):
        super().__init__(parent)
        self.settings = settings
        self.on_convert = on_convert    # callable(files, target_ext)
        self.overlay = RadialOverlay(self._handle_drop)
        self.visible = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._active = False

    def start(self):
        """Install the Windows hooks and start polling. Returns True
        when the radial is live (Windows only)."""
        if not hooks.IS_WINDOWS:
            return False
        try:
            hooks.install_hooks()
        except Exception:
            return False
        self._active = True
        self._timer.start(20)           # 50 Hz state polling
        return True

    def stop(self):
        self._timer.stop()
        self._hide()
        if self._active:
            hooks.remove_hooks()
            self._active = False

    # -- internals -----------------------------------------------------------
    def _handle_drop(self, files, target_ext):
        self.visible = False
        if target_ext:
            self.on_convert(files, target_ext)

    def _poll(self):
        now = time.time()
        state = hooks.STATE
        want = state.dragging and hooks.trigger_active(
            self.settings.get("activation_key"))
        if want and not self.visible:
            self._show()
        elif self.visible:
            if state.esc_pressed_at > now - 0.2:
                self._hide()
            elif (not state.lbutton_down
                    and now - state.button_up_at > 0.3
                    and now - self.overlay.drop_completed_at > 0.3):
                self._hide()

    def _show(self):
        state = hooks.STATE
        self.overlay.reset()
        self.overlay.move(state.cursor_x - OVERLAY_SIZE // 2,
                          state.cursor_y - OVERLAY_SIZE // 2)
        self.overlay.show()
        self.visible = True

    def _hide(self):
        self.overlay.hide()
        self.visible = False
