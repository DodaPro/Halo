# -*- coding: utf-8 -*-
"""
Halo — Windows drag/activation-key detection (low-level hooks)
==============================================================
Extracted from the Phase 0 prototype, which proved this mechanism on a
real Windows machine (2026-12-01: ALT / CTRL+ALT / SHIFT / CTRL all
detected during Explorer drags, drops received by the radial overlay).

The hook callbacks only RECORD state in DragState. All GUI work happens
in the Qt thread, driven by a QTimer polling this state (see
halo/ui/radial.py) — calling GUI code from a low-level hook callback is
a classic crash source, and slow callbacks get hooks removed by Windows.

Windows-only: on other platforms install_hooks() is a no-op returning
False, so the rest of the app can be developed/tested anywhere.
"""

import ctypes
import sys
import time
from ctypes import wintypes

IS_WINDOWS = sys.platform == "win32"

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


def trigger_active(mode):
    """Is the configured activation trigger held right now?
    mode comes from settings: 'alt' | 'ctrl+alt' | 'shift' | 'ctrl'."""
    m = (mode or "alt").lower()
    if m == "ctrl+alt":
        return STATE.ctrl_down and STATE.alt_down
    if m == "shift":
        return STATE.shift_down
    if m == "ctrl":
        return STATE.ctrl_down
    return STATE.alt_down


if IS_WINDOWS:
    class MSLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD),
                    ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.c_void_p)]

    class KBDLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = [("vkCode", wintypes.DWORD),
                    ("scanCode", wintypes.DWORD),
                    ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.c_void_p)]

    _user32 = ctypes.windll.user32
    _kernel32 = ctypes.windll.kernel32

    HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int,
                                  wintypes.WPARAM, wintypes.LPARAM)

    # ctypes assumes 32-bit int for return values and arguments unless
    # told otherwise. On 64-bit Windows that truncates HMODULE/HHOOK
    # handles, and SetWindowsHookExW then fails with ERROR_MOD_NOT_FOUND
    # ("The specified module could not be found") — the exact crash the
    # Phase 0 prototype hit on its first real-Windows run. Declare the
    # real pointer-sized signatures.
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
            info = ctypes.cast(lParam,
                               ctypes.POINTER(MSLLHOOKSTRUCT)).contents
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
            info = ctypes.cast(lParam,
                               ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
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
        h1 = _user32.SetWindowsHookExW(WH_MOUSE_LL, _mouse_hook_proc,
                                       module, 0)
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
        return True

    def remove_hooks():
        for h in _hooks:
            _user32.UnhookWindowsHookEx(h)
        _hooks.clear()

else:  # non-Windows: development/testing fallback
    def install_hooks():
        return False

    def remove_hooks():
        pass
