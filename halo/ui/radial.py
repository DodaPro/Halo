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
    (the hooks themselves never touch the GUI). The CONTROLLER owns
    visibility: the overlay never hides itself, so nothing that
    happens inside Qt's drag events can make the circle vanish while
    the user is still holding the file.
  * Look (approved reference design): a solid wheel of coloured
    wedges on a dark plate, thin dark separators, a dark hub showing
    the source format. On hover a wedge pops out smoothly, grows,
    lightens and casts a soft shadow while the others dim slightly.
"""

import math
import os
import time

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (QColor, QFont, QPainter, QPainterPath, QPen,
                           QRadialGradient)
from PySide6.QtWidgets import QWidget

from ..core import detector, hooks, registry
from .colors import color_for

OVERLAY_SIZE = 300          # px, square window
PLATE_R = 148               # dark backing disc (rim + separators)
OUTER_R = 139               # wedge outer radius
HUB_R = 54                  # center hub radius
INNER_R = HUB_R + 3         # wedge inner radius (hub covers the seam)
GAP_DEG = 0.9               # separator gap, degrees per side
GENERIC_LABELS = ["PDF", "DOCX", "TXT", "?"]

_PLATE = QColor("#191a1e")
_PLATE_RIM = QColor("#2e2f34")
_HUB = QColor("#1e1f24")
_HUB_RIM = QColor("#34353b")
_LABEL = QColor("#17181c")


def _point(center, radius, deg):
    rad = math.radians(deg)
    return QPointF(center.x() + radius * math.cos(rad),
                   center.y() - radius * math.sin(rad))


def _arc_points(center, radius, a0, a1, step_deg=3.0):
    """Sampled points along an arc — used instead of QPainterPath
    .arcTo, whose sweep direction in a path proved unreliable here
    (it filled nothing and swept the long way around)."""
    span = a1 - a0
    steps = max(2, int(abs(span) / step_deg))
    return [_point(center, radius, a0 + span * k / steps)
            for k in range(steps + 1)]


def _wedge_path(center, r_in, r_out, a0, a1):
    """Annular sector from angle a0 to a1 (degrees, math convention)
    with rounded outer corners; inner corners tuck under the hub."""
    corner = 9.0
    trim = math.degrees(math.atan2(corner, r_out))
    path = QPainterPath()
    outer = _arc_points(center, r_out, a0 + trim, a1 - trim)
    path.moveTo(outer[0])
    for pt in outer[1:]:
        path.lineTo(pt)
    path.quadTo(_point(center, r_out, a1),
                _point(center, r_out - corner, a1))
    inner = _arc_points(center, r_in, a1, a0, step_deg=4.0)
    for pt in inner:
        path.lineTo(pt)
    path.lineTo(_point(center, r_out - corner, a0))
    path.quadTo(_point(center, r_out, a0),
                _point(center, r_out, a0 + trim))
    path.closeSubpath()
    return path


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
        self.on_hide_request = None     # callable() set by the controller
        self.targets = []               # ['.pdf', ...] parallel to labels
        self.labels = list(GENERIC_LABELS)
        self.source_ext = None
        self.hover_index = -1
        self.drop_completed_at = 0.0
        self.subtext = "Drop on a format"
        # Per-segment hover animation, 0.0 (resting) .. 1.0 (fully
        # popped). Advanced by a 60 fps timer while visible; ~140 ms
        # ease-out in and out.
        self._anim = [0.0] * len(self.labels)
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(16)
        self._anim_timer.timeout.connect(self._tick_anim)

    def reset(self):
        self.targets = []
        self.labels = list(GENERIC_LABELS)
        self.source_ext = None
        self.hover_index = -1
        self._anim = [0.0] * len(self.labels)
        self.update()

    # -- hover animation -----------------------------------------------------
    def showEvent(self, event):
        super().showEvent(event)
        self._anim_timer.start()

    def hideEvent(self, event):
        self._anim_timer.stop()
        super().hideEvent(event)

    def _tick_anim(self):
        moved = False
        for i in range(len(self._anim)):
            target = 1.0 if i == self.hover_index else 0.0
            diff = target - self._anim[i]
            if abs(diff) > 0.01:
                self._anim[i] += diff * 0.30
                moved = True
            elif self._anim[i] != target:
                self._anim[i] = target
                moved = True
        if moved:
            self.update()

    # -- segment geometry --------------------------------------------------
    def _segment_at(self, pos):
        c = QPointF(OVERLAY_SIZE / 2, OVERLAY_SIZE / 2)
        d = math.hypot(pos.x() - c.x(), pos.y() - c.y())
        if d < HUB_R or d > OUTER_R + 14 or not self.labels:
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
        # soft shadow + dark plate (rim and separators show through
        # the gaps between wedges)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 55))
        p.drawEllipse(c + QPointF(0, 4), PLATE_R, PLATE_R)
        p.setBrush(_PLATE)
        p.setPen(QPen(_PLATE_RIM, 1))
        p.drawEllipse(c, PLATE_R, PLATE_R)

        n = len(self.labels)
        hover_v = self._anim[self.hover_index] \
            if 0 <= self.hover_index < len(self._anim) else 0.0
        if n:
            step = 360.0 / n
            for i, label in enumerate(self.labels):
                mid = 90 - step * i
                a0 = mid - step / 2 + GAP_DEG
                a1 = mid + step / 2 - GAP_DEG
                v = self._anim[i] if i < len(self._anim) else 0.0
                base = color_for(self.targets[i]) if self.targets \
                    else color_for("." + label.lower())
                oc = c + _point(QPointF(0, 0), v * 15, mid)
                r_out = OUTER_R + v * 8
                path = _wedge_path(oc, INNER_R, r_out, a0, a1)
                if v > 0.02:
                    # soft shadow under the popped wedge
                    for dy, alpha in ((9, 36), (5, 62)):
                        shadow = QPainterPath(path)
                        shadow.translate(0, dy)
                        p.setPen(Qt.NoPen)
                        p.setBrush(QColor(0, 0, 0, int(alpha * v)))
                        p.drawPath(shadow)
                # NOTE: the 4-arg QRadialGradient(center, innerR,
                # focal, outerR) constructor yields an EMPTY gradient
                # in this PySide6 build (verified: paints nothing) —
                # use the 2-arg form with the stop remapped instead.
                grad = QRadialGradient(oc, r_out)
                grad.setColorAt(0.0, base.lighter(100 + int(14 * v)))
                grad.setColorAt(INNER_R / r_out,
                                base.lighter(100 + int(14 * v)))
                grad.setColorAt(1.0, base.lighter(104 + int(22 * v)))
                p.setPen(Qt.NoPen)
                p.setBrush(grad)
                p.drawPath(path)
                if hover_v > 0.02 and i != self.hover_index:
                    # the rest of the wheel dims while one wedge pops
                    p.setBrush(QColor(8, 8, 10, int(38 * hover_v)))
                    p.drawPath(path)
                if v > 0.02:
                    # thin white line on the wedge's inner edge
                    edge = QPainterPath()
                    pts = _arc_points(oc, INNER_R + 1, a0, a1,
                                      step_deg=4.0)
                    edge.moveTo(pts[0])
                    for pt in pts[1:]:
                        edge.lineTo(pt)
                    p.setPen(QPen(QColor(255, 255, 255, int(210 * v)), 2))
                    p.setBrush(Qt.NoBrush)
                    p.drawPath(edge)
                font = QFont("Segoe UI", 11, QFont.Bold)
                font.setPointSizeF(11 + 2.4 * v)
                p.setFont(font)
                lp = oc + _point(QPointF(0, 0), (INNER_R + r_out) / 2, mid)
                p.setPen(_LABEL)
                p.drawText(QRectF(lp.x() - 42, lp.y() - 13, 84, 26),
                           Qt.AlignCenter, label)

        # hub — dark in both themes, per the reference design
        p.setPen(QPen(_HUB_RIM, 1))
        p.setBrush(_HUB)
        p.drawEllipse(c, HUB_R, HUB_R)
        center = (self.source_ext.upper().lstrip(".")
                  if self.source_ext else "HALO")
        p.setPen(QColor("#f5f6f8"))
        p.setFont(QFont("Segoe UI", 16, QFont.Bold))
        p.drawText(QRectF(c.x() - HUB_R, c.y() - 24, HUB_R * 2, 28),
                   Qt.AlignCenter, center)
        p.setFont(QFont("Segoe UI", 9))
        p.setPen(QColor("#9a9ba1"))
        p.drawText(QRectF(c.x() - HUB_R, c.y() + 4, HUB_R * 2, 18),
                   Qt.AlignCenter, self.subtext)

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
            self._anim = [0.0] * len(self.labels)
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
        # Do NOT hide here. Qt can fire dragLeave while the drag is
        # still very much alive (moving across the hub did exactly
        # that), and a hidden drop target can never be re-entered —
        # the circle vanished mid-drag. The controller owns
        # visibility and hides the circle only when the drag truly
        # ends (button released), on drop, or on Esc.
        self.hover_index = -1
        self.update()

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
        if self.on_hide_request:
            self.on_hide_request()


class RadialController(QObject):
    """Polls the hook state and shows/hides the overlay; turns drops
    into conversion requests via the on_convert callback."""

    def __init__(self, parent, settings, on_convert):
        super().__init__(parent)
        self.settings = settings
        self.on_convert = on_convert    # callable(files, target_ext)
        self.overlay = RadialOverlay(self._handle_drop)
        self.overlay.on_hide_request = self._hide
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
        vis = self.overlay.isVisible()
        if want and not vis and now - self.overlay.drop_completed_at > 0.35:
            self._show()
        elif vis:
            if state.esc_pressed_at > now - 0.25:
                self._hide()
            elif not state.lbutton_down \
                    and now - state.button_up_at > 0.35:
                # the drag is over (dropped elsewhere or cancelled):
                # only NOW may the circle go away. While the button
                # is held it stays, wherever the file moves.
                self._hide()
        self.visible = self.overlay.isVisible()

    def _show(self):
        state = hooks.STATE
        self.overlay.reset()
        self.overlay.subtext = (
            "أفلت على صيغة" if self.settings.get("language") == "ar"
            else "Drop on a format")
        self.overlay.move(state.cursor_x - OVERLAY_SIZE // 2,
                          state.cursor_y - OVERLAY_SIZE // 2)
        self.overlay.show()
        self.visible = True

    def _hide(self):
        self.overlay.hide()
        self.visible = False
