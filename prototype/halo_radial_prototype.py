# -*- coding: utf-8 -*-
"""
Halo — Phase 0 Prototype: Alt Radial Drop Target
=================================================
Goal of this prototype (nothing else):
  1) Detect, system-wide on Windows, that the user is DRAGGING something
     with the left mouse button (e.g. a file from Explorer).
  2) When the user presses ALT *during* that drag, show a transparent,
     always-on-top radial (circle) window AT THE CURSOR that is a real
     OLE drop target.
  3) When the file is dropped on one of the circle's segments, report
     WHICH file and WHICH target format segment received the drop.

v2 changes (after review):
  * The drop target FORCES the Copy drop-effect (DROPEFFECT_COPY) no
    matter which modifier is held. This matters: with ALT held, Windows
    proposes a LINK effect ("create shortcut"), and with SHIFT it
    proposes MOVE — accepting MOVE from Explorer would DELETE the
    original file after the drop. Forcing Copy makes the drop succeed
    under ALT and keeps originals untouchable, always.
  * The activation trigger is selectable in the control window:
    ALT (default), CTRL+ALT, SHIFT, or CTRL — the same mechanism the
    real app's settings will expose (any key / 2-key combo).

No real conversion happens here. Everything is written to a log file
(halo_phase0_log.txt, next to this script) and shown in the control
window, so the test result can be shared back for a verdict.

Run (Windows):
    pip install PySide6
    python halo_radial_prototype.py
or double-click run_phase0.bat

How to test:
    1) Launch the prototype. A small control window opens.
    2) Open any Explorer folder with a PDF (or PNG / MP4 / MP3) in it.
    3) Drag the file with the mouse, and WHILE dragging press ALT.
       -> The Halo circle should appear at the cursor.
    4) Drop the file on one of the segments (e.g. DOCX).
       -> The control window + log show: file path + chosen format.
    5) Also test the failure paths: drag without ALT (nothing should
       happen), press ESC mid-drag (circle should disappear), drop the
       file outside the circle (circle should disappear, no conversion).

Technical notes:
  * Drag + ALT detection uses low-level Windows hooks
    (WH_MOUSE_LL / WH_KEYBOARD_LL) installed with ctypes — no admin
    rights needed, and no third-party hook library.
  * The hooks only RECORD state. A QTimer in the Qt thread polls that
    state 50x/sec and does all GUI work, so the hook callbacks stay
    fast and never touch the GUI directly (calling GUI code from a
    low-level hook callback is a classic crash source).
  * Windows cannot tell us WHAT is being dragged while the drag is in
    progress (the OLE drag source owns that data). We learn the file
    list from the drop target itself: Qt's mime data exposes the URLs
    on dragEnter, which is when the circle switches its segments to
    match the dragged file's type. That is the honest mechanism, and
    this prototype exists to prove it works on a real machine.
"""

import ctypes
import math
import os
import sys
import time
from ctypes import wintypes

# --------------------------------------------------------------------------
# Logging
# --------------------------------------------------------------------------

LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "halo_phase0_log.txt")


def log(msg):
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), msg)
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass
    print(line)
    if _log_sink is not None:
        _log_sink(line)


_log_sink = None  # set by the control window once the GUI exists

# --------------------------------------------------------------------------
# Format table (prototype subset — the real registry comes in Phase 1)
# --------------------------------------------------------------------------

FORMATS = {
    ".pdf":  ["DOCX", "XLSX", "PPTX", "TXT", "PNG"],
    ".png":  ["JPG", "WEBP", "SVG", "PDF", "ICO"],
    ".jpg":  ["PNG", "WEBP", "SVG", "PDF", "ICO"],
    ".jpeg": ["PNG", "WEBP", "SVG", "PDF", "ICO"],
    ".mp4":  ["MP3", "GIF", "MKV", "WEBM", "WAV"],
    ".mkv":  ["MP4", "MP3", "GIF", "WEBM"],
    ".mp3":  ["WAV", "FLAC", "OGG", "M4A"],
    ".wav":  ["MP3", "FLAC", "OGG", "M4A"],
    ".docx": ["PDF", "TXT", "HTML"],
    ".xlsx": ["PDF", "CSV"],
}
GENERIC_FORMATS = ["PDF", "DOCX", "TXT", "?"]

# --------------------------------------------------------------------------
# Win32 low-level hooks: drag + ALT detection (state only, no GUI calls)
# --------------------------------------------------------------------------

WH_MOUSE_LL = 14
WH_KEYBOARD_LL = 13
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_MOUSEMOVE = 0x0200
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
VK_MENU = 0x12          # ALT (generic)
VK_LMENU = 0xA4
VK_RMENU = 0xA5
VK_CONTROL = 0x11       # CTRL (generic)
VK_LCONTROL = 0xA2
VK_RCONTROL = 0xA3
VK_SHIFT = 0x10         # SHIFT (generic)
VK_LSHIFT = 0xA0
VK_RSHIFT = 0xA1
VK_ESCAPE = 0x1B
DRAG_THRESHOLD_PX = 8   # mouse must move this far with button held = a drag


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD),
                ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_void_p)]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD),
                ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_void_p)]


class DragState:
    """Written by the hook callbacks, read by the Qt timer. Plain fields
    only — CPython makes these simple reads/writes effectively atomic."""

    def __init__(self):
        self.lbutton_down = False
        self.down_x = 0
        self.down_y = 0
        self.cursor_x = 0
        self.cursor_y = 0
        self.dragging = False       # button held AND moved past threshold
        self.alt_down = False
        self.ctrl_down = False
        self.shift_down = False
        self.alt_pressed_at = 0.0   # time() of last ALT keydown
        self.esc_pressed_at = 0.0   # time() of last ESC keydown
        self.button_up_at = 0.0     # time() of last LBUTTONUP


STATE = DragState()

# Activation trigger, selectable from the control window (mirrors the
# real app's setting: any single key, or a 2-key combo at most).
TRIGGER = {"mode": "ALT"}  # ALT | CTRL+ALT | SHIFT | CTRL


def trigger_active():
    m = TRIGGER["mode"]
    if m == "ALT":
        return STATE.alt_down
    if m == "CTRL+ALT":
        return STATE.ctrl_down and STATE.alt_down
    if m == "SHIFT":
        return STATE.shift_down
    if m == "CTRL":
        return STATE.ctrl_down
    return False

_user32 = ctypes.windll.user32
_kernel32 = ctypes.windll.kernel32

HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int,
                              wintypes.WPARAM, wintypes.LPARAM)

# ctypes assumes 32-bit int for return values and arguments unless told
# otherwise. On 64-bit Windows that truncates HMODULE/HHOOK handles, and
# SetWindowsHookExW then fails with ERROR_MOD_NOT_FOUND ("The specified
# module could not be found"). Declare the real pointer-sized signatures.
_user32.SetWindowsHookExW.restype = ctypes.c_void_p
_user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC,
                                      ctypes.c_void_p, wintypes.DWORD]
_user32.CallNextHookEx.restype = ctypes.c_ssize_t
_user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                   wintypes.WPARAM, wintypes.LPARAM]
_user32.UnhookWindowsHookEx.restype = wintypes.BOOL
_user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
_kernel32.GetModuleHandleW.restype = ctypes.c_void_p
_kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]


def _mouse_proc(nCode, wParam, lParam):
    if nCode == 0:  # HC_ACTION
        info = ctypes.cast(lParam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
        STATE.cursor_x, STATE.cursor_y = info.pt.x, info.pt.y
        if wParam == WM_LBUTTONDOWN:
            STATE.lbutton_down = True
            STATE.dragging = False
            STATE.down_x, STATE.down_y = info.pt.x, info.pt.y
        elif wParam == WM_MOUSEMOVE and STATE.lbutton_down:
            if (abs(info.pt.x - STATE.down_x) > DRAG_THRESHOLD_PX or
                    abs(info.pt.y - STATE.down_y) > DRAG_THRESHOLD_PX):
                STATE.dragging = True
        elif wParam == WM_LBUTTONUP:
            STATE.lbutton_down = False
            STATE.dragging = False
            STATE.button_up_at = time.time()
    return _user32.CallNextHookEx(None, nCode, wParam, lParam)


def _keyboard_proc(nCode, wParam, lParam):
    if nCode == 0:
        info = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
        vk = info.vkCode
        down = wParam in (WM_KEYDOWN, WM_SYSKEYDOWN)
        up = wParam in (WM_KEYUP, WM_SYSKEYUP)
        if vk in (VK_MENU, VK_LMENU, VK_RMENU):
            if down:
                if not STATE.alt_down:
                    STATE.alt_pressed_at = time.time()
                STATE.alt_down = True
            elif up:
                STATE.alt_down = False
        elif vk in (VK_CONTROL, VK_LCONTROL, VK_RCONTROL):
            if down:
                STATE.ctrl_down = True
            elif up:
                STATE.ctrl_down = False
        elif vk in (VK_SHIFT, VK_LSHIFT, VK_RSHIFT):
            if down:
                STATE.shift_down = True
            elif up:
                STATE.shift_down = False
        elif vk == VK_ESCAPE and wParam == WM_KEYDOWN:
            STATE.esc_pressed_at = time.time()
    return _user32.CallNextHookEx(None, nCode, wParam, lParam)


# Keep references alive — if these are garbage-collected the hooks die.
_mouse_hook_proc = HOOKPROC(_mouse_proc)
_keyboard_hook_proc = HOOKPROC(_keyboard_proc)
_hooks = []


def install_hooks():
    module = _kernel32.GetModuleHandleW(None)
    ctypes.set_last_error(0)
    h1 = _user32.SetWindowsHookExW(WH_MOUSE_LL, _mouse_hook_proc, module, 0)
    err1 = ctypes.get_last_error()
    ctypes.set_last_error(0)
    h2 = _user32.SetWindowsHookExW(WH_KEYBOARD_LL, _keyboard_hook_proc,
                                   module, 0)
    err2 = ctypes.get_last_error()
    if not h1:
        raise ctypes.WinError(err1)
    if not h2:
        raise ctypes.WinError(err2)
    _hooks.extend([h1, h2])
    log("Hooks installed (mouse + keyboard, low-level, system-wide).")


def remove_hooks():
    for h in _hooks:
        _user32.UnhookWindowsHookEx(h)
    _hooks.clear()

# --------------------------------------------------------------------------
# Qt GUI
# --------------------------------------------------------------------------

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QApplication, QComboBox, QHBoxLayout,
                               QLabel, QMainWindow, QPlainTextEdit,
                               QPushButton, QVBoxLayout, QWidget)

OVERLAY_SIZE = 300          # px, square window
INNER_R = 46                # center circle radius
OUTER_R = 148               # ring outer radius


class RadialOverlay(QWidget):
    """Transparent, always-on-top circle that is a real OLE drop target."""

    def __init__(self, on_result):
        super().__init__(None,
                         Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                         Qt.Tool | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAcceptDrops(True)
        self.resize(OVERLAY_SIZE, OVERLAY_SIZE)
        self.on_result = on_result
        self.labels = list(GENERIC_FORMATS)
        self.source_ext = None
        self.source_files = []
        self.hover_index = -1
        self.drop_completed_at = 0.0

    # -- segment geometry --------------------------------------------------
    def _segment_at(self, pos):
        """Return segment index for a widget position, or -1."""
        c = QPointF(OVERLAY_SIZE / 2, OVERLAY_SIZE / 2)
        d = math.hypot(pos.x() - c.x(), pos.y() - c.y())
        if d < INNER_R or d > OUTER_R:
            return -1
        ang = (math.degrees(math.atan2(-(pos.y() - c.y()),
                                       pos.x() - c.x())) + 360) % 360
        step = 360.0 / len(self.labels)
        # First segment centered at the top (90 degrees).
        idx = int(((90 - ang) % 360 + step / 2) // step) % len(self.labels)
        return idx

    # -- painting ------------------------------------------------------------
    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        c = QPointF(OVERLAY_SIZE / 2, OVERLAY_SIZE / 2)
        n = len(self.labels)
        step = 360.0 / n
        font = QFont("Segoe UI", 11, QFont.Bold)
        p.setFont(font)
        for i, label in enumerate(self.labels):
            start = 90 - step * i - step / 2  # Qt angles: 0 = 3 o'clock, CCW
            path = QPainterPath()
            path.moveTo(c)
            path.arcTo(QRectF(c.x() - OUTER_R, c.y() - OUTER_R,
                              OUTER_R * 2, OUTER_R * 2), start, step)
            path.closeSubpath()
            if i == self.hover_index:
                fill = QColor(66, 217, 245, 235)     # Halo cyan, hovered
            else:
                fill = QColor(16, 32, 48, 225)       # deep navy, idle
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
        # center disc
        p.setPen(QPen(QColor(66, 217, 245, 200), 1.5))
        p.setBrush(QColor(10, 22, 34, 235))
        p.drawEllipse(c, INNER_R, INNER_R)
        p.setPen(QColor(235, 248, 250))
        p.setFont(QFont("Segoe UI", 10, QFont.Bold))
        center_text = (self.source_ext.upper().lstrip(".")
                       if self.source_ext else "HALO")
        p.drawText(QRectF(c.x() - INNER_R, c.y() - 22, INNER_R * 2, 24),
                   Qt.AlignCenter, center_text)
        p.setFont(QFont("Segoe UI", 7))
        p.setPen(QColor(170, 205, 215))
        p.drawText(QRectF(c.x() - INNER_R, c.y() + 2, INNER_R * 2, 16),
                   Qt.AlignCenter, "drop on a format")

    # -- drag & drop events (the actual OLE drop target proof) ---------------
    def dragEnterEvent(self, event):
        md = event.mimeData()
        urls = [u.toLocalFile() for u in md.urls() if u.isLocalFile()]
        log("dragEnter: formats=%s files=%s" %
            (md.formats(), urls if urls else "(not visible yet)"))
        if urls:
            self.source_files = urls
            ext = os.path.splitext(urls[0])[1].lower()
            if ext in FORMATS:
                self.source_ext = ext
                self.labels = list(FORMATS[ext])
                log("Segments switched for %s -> %s" % (ext, self.labels))
                self.update()
        if md.hasUrls():
            # Force COPY: never accept the proposed LINK (ALT) or MOVE
            # (SHIFT) effect — MOVE from Explorer would delete originals.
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
        log("dragLeave: drag left the circle without dropping.")
        self.hide()

    def dropEvent(self, event):
        md = event.mimeData()
        urls = [u.toLocalFile() for u in md.urls() if u.isLocalFile()]
        idx = self._segment_at(event.position().toPoint())
        target = self.labels[idx] if idx >= 0 else "(center / no format)"
        self.drop_completed_at = time.time()
        log("DROP RECEIVED: files=%s -> target segment: %s" % (urls, target))
        if urls:
            event.setDropAction(Qt.CopyAction)
            event.accept()
            self.on_result(urls, target)
        self.hide()


class ControlWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Halo — Phase 0 Prototype")
        self.resize(560, 420)
        self.overlay = RadialOverlay(self._on_drop_result)
        self.overlay_visible = False

        self.view = QPlainTextEdit(readOnly=True)
        self.view.setPlaceholderText("Events will appear here…")
        btn = QPushButton("Hide circle now (test)")
        btn.clicked.connect(self._hide_overlay)
        hint = QLabel(
            "Test: drag a file from Explorer, hold the activation key\n"
            "while dragging, then drop it on a segment of the circle.")
        self.trigger_combo = QComboBox()
        self.trigger_combo.addItems(["ALT", "CTRL+ALT", "SHIFT", "CTRL"])
        self.trigger_combo.currentTextChanged.connect(self._trigger_changed)
        trigger_row = QHBoxLayout()
        trigger_row.addWidget(QLabel("Activation key:"))
        trigger_row.addWidget(self.trigger_combo)
        trigger_row.addStretch(1)
        layout = QVBoxLayout()
        layout.addWidget(hint)
        layout.addLayout(trigger_row)
        layout.addWidget(self.view)
        layout.addWidget(btn)
        central = QWidget()
        central.setLayout(layout)
        self.setCentralWidget(central)

        global _log_sink
        _log_sink = self._append

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll_state)
        self.timer.start(20)  # 50 Hz state polling

    def _trigger_changed(self, mode):
        TRIGGER["mode"] = mode
        log("Activation key set to: %s" % mode)

    def _append(self, line):
        self.view.appendPlainText(line)

    def _on_drop_result(self, files, target):
        for f in files:
            self._append("✔ WOULD CONVERT: %s  ->  %s" % (f, target))
        log("RESULT: %d file(s) -> %s" % (len(files), target))

    # -- the state machine driven by the hooks -------------------------------
    def _poll_state(self):
        now = time.time()
        want_visible = (STATE.dragging and trigger_active())
        if want_visible and not self.overlay_visible:
            self._show_overlay()
        elif self.overlay_visible:
            # Hide when: ESC pressed, or the mouse button went up and no
            # drop landed on us within 300 ms (dropped elsewhere/cancelled).
            if STATE.esc_pressed_at > now - 0.2:
                log("ESC during drag -> circle hidden.")
                self._hide_overlay()
            elif (not STATE.lbutton_down and
                    now - STATE.button_up_at > 0.3 and
                    now - self.overlay.drop_completed_at > 0.3):
                log("Drag ended outside the circle -> circle hidden.")
                self._hide_overlay()

    def _show_overlay(self):
        x = STATE.cursor_x - OVERLAY_SIZE // 2
        y = STATE.cursor_y - OVERLAY_SIZE // 2
        self.overlay.move(x, y)
        self.overlay.labels = list(GENERIC_FORMATS)
        self.overlay.source_ext = None
        self.overlay.hover_index = -1
        self.overlay.show()
        self.overlay_visible = True
        log("%s + drag detected -> circle shown at cursor (%d, %d)."
            % (TRIGGER["mode"], STATE.cursor_x, STATE.cursor_y))

    def _hide_overlay(self):
        self.overlay.hide()
        self.overlay_visible = False

    def closeEvent(self, event):
        remove_hooks()
        log("Prototype closed, hooks removed.")
        event.accept()


def main():
    if sys.platform != "win32":
        print("This prototype only runs on Windows.")
        return 1
    with open(LOG_PATH, "w", encoding="utf-8") as f:
        f.write("=== Halo Phase 0 prototype — new session ===\n")
    app = QApplication(sys.argv)
    install_hooks()
    win = ControlWindow()
    win.show()
    log("Prototype ready. Drag a file in Explorer and press ALT.")
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
