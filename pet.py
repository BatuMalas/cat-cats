"""Windows transparent click-through desktop pet with Interactive Typing Cat."""

from __future__ import annotations

import ctypes
from ctypes import POINTER, byref, c_float, c_uint, c_void_p, HRESULT, wintypes
import json
import random
import sys
import time
import uuid
from pathlib import Path

from PyQt6.QtCore import QPoint, Qt, QTimer
from PyQt6.QtGui import QAction, QActionGroup, QColor, QCursor, QFont, QIcon, QPainter, QPixmap, QTransform
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from state_machine import ANIM_STATES, DigitalBug, FallingLetter, FallingProp, KnockEvent, PetStateMachine, ToyMouse

__version__ = "1.0.0"

CHARACTER_LABELS = {
    "black": "Kucing Hitam",
    "orange": "Kucing Oren",
    "white": "Kucing Putih",
    "golden": "Anjing Golden",
    "poodle": "Anjing Poodle",
    "spike": "Anjing Spike",
}
DOG_CHARACTERS = {"golden", "poodle", "spike"}
SIZES = {
    "Kecil (64px)": 64,
    "Sedang (96px)": 96,
    "Besar (128px)": 128,
}
_SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}


def discover_characters(assets_dir: Path) -> dict[str, str]:
    """Scan assets_dir for character folders containing PNG sprites."""
    if not assets_dir.is_dir():
        return {}
    found: dict[str, str] = {}
    for entry in sorted(assets_dir.iterdir()):
        if entry.is_dir() and any(entry.glob("*.png")):
            found[entry.name] = CHARACTER_LABELS.get(
                entry.name, entry.name.replace("_", " ").replace("-", " ").title()
            )
    return found


def get_character_icon(assets_dir: Path, character: str) -> Path | None:
    """Return idle_0.png or the first available PNG in the character folder."""
    char_dir = assets_dir / character
    idle0 = char_dir / "idle_0.png"
    if idle0.exists():
        return idle0
    pngs = sorted(char_dir.glob("*.png"))
    return pngs[0] if pngs else None


def is_rect_fullscreen(
    win_rect: tuple[int, int, int, int],
    monitor_rect: tuple[int, int, int, int],
) -> bool:
    """Return True if win_rect covers the entire monitor_rect."""
    wl, wt, wr, wb = win_rect
    ml, mt, mr, mb = monitor_rect
    return (wr - wl) > 0 and (wb - wt) > 0 and wl <= ml and wt <= mt and wr >= mr and wb >= mb


class _MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


def is_foreground_fullscreen(ignore_hwnd: int = 0) -> bool:
    """Detect whether the current foreground Windows app is fullscreen."""
    if sys.platform != "win32":
        return False
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    if not hwnd or hwnd == ignore_hwnd:
        return False
    if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
        return False

    class_buf = ctypes.create_unicode_buffer(128)
    user32.GetClassNameW(hwnd, class_buf, 128)
    if class_buf.value in _SHELL_CLASSES:
        return False

    win_rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(win_rect)):
        return False

    hmon = user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
    if not hmon:
        return False
    mon_info = _MONITORINFO()
    mon_info.cbSize = ctypes.sizeof(_MONITORINFO)
    if not user32.GetMonitorInfoW(hmon, ctypes.byref(mon_info)):
        return False

    return is_rect_fullscreen(
        (win_rect.left, win_rect.top, win_rect.right, win_rect.bottom),
        (mon_info.rcMonitor.left, mon_info.rcMonitor.top, mon_info.rcMonitor.right, mon_info.rcMonitor.bottom),
    )


def apply_windows_click_through(hwnd: int) -> None:
    """Ensure the window is truly click-through on Windows via WS_EX_TRANSPARENT."""
    if sys.platform != "win32":
        return
    gwl_exstyle = -20
    ws_ex_layered = 0x00080000
    ws_ex_transparent = 0x00000020
    ws_ex_toolwindow = 0x00000080
    user32 = ctypes.windll.user32
    style = user32.GetWindowLongW(hwnd, gwl_exstyle)
    user32.SetWindowLongW(hwnd, gwl_exstyle, style | ws_ex_layered | ws_ex_transparent | ws_ex_toolwindow)


class GlobalKeyPoller:
    """Lightweight Windows global key-press detector using GetAsyncKeyState."""

    def __init__(self) -> None:
        self._prev_down: set[int] = set()
        self._user32 = ctypes.windll.user32 if sys.platform == "win32" else None

    def poll(self) -> tuple[bool, str | None, bool, bool, bool]:
        if self._user32 is None:
            return False, None, False, False, False

        pressed_now = False
        typed_char: str | None = None
        laser_toggle = False
        copy_triggered = False
        paste_triggered = False
        current_down: set[int] = set()

        ctrl_down = bool(self._user32.GetAsyncKeyState(0x11) & 0x8000)
        alt_down = bool(self._user32.GetAsyncKeyState(0x12) & 0x8000)

        # Check alphanumeric, space, and common punctuation virtual keys (skip mouse 0x01..0x06)
        for vk in range(0x08, 0xDF):
            if self._user32.GetAsyncKeyState(vk) & 0x8000:
                current_down.add(vk)
                if vk not in self._prev_down:
                    if vk == 0x4C and ctrl_down and alt_down:  # Ctrl+Alt+L
                        laser_toggle = True
                    elif vk == 0x43 and ctrl_down and not alt_down:  # Ctrl+C
                        copy_triggered = True
                    elif vk == 0x56 and ctrl_down and not alt_down:  # Ctrl+V
                        paste_triggered = True
                    elif not ctrl_down and not alt_down and vk not in (
                        0x10, 0x11, 0x12, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5
                    ):
                        pressed_now = True
                        if 0x41 <= vk <= 0x5A or 0x30 <= vk <= 0x39:
                            typed_char = chr(vk)
                        elif vk == 0x20:
                            typed_char = " "
                        elif vk == 0x08:
                            typed_char = "\b"

        self._prev_down = current_down
        return pressed_now, typed_char, laser_toggle, copy_triggered, paste_triggered


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    ]

    def __init__(self, guid_str: str) -> None:
        u = uuid.UUID(guid_str)
        super().__init__(
            u.time_low,
            u.time_mid,
            u.time_hi_version,
            (ctypes.c_ubyte * 8).from_buffer_copy(u.bytes[8:]),
        )


def _com_vtable_call(ptr: c_void_p, index: int, restype: object, *argtypes: object):
    vtbl = ctypes.cast(ptr, POINTER(POINTER(c_void_p))).contents
    fn_type = ctypes.WINFUNCTYPE(restype, c_void_p, *argtypes)
    return fn_type(vtbl[index])


class WindowsAudioDetector:
    """Detect active system audio playback via Windows Core Audio IAudioMeterInformation."""

    def __init__(self, threshold: float = 0.002) -> None:
        self.threshold = threshold
        self._meter_ptr: c_void_p | None = None
        self._initialized = False

    def _acquire_meter(self) -> bool:
        if sys.platform != "win32":
            return False
        try:
            ole32 = ctypes.oledll.ole32
            if not self._initialized:
                ole32.CoInitialize(None)
                self._initialized = True
            clsid_enum = _GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}")
            iid_enum = _GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
            iid_meter = _GUID("{C02216F6-8C67-4B5B-9D00-D008E73E0064}")

            enum_ptr = c_void_p()
            ole32.CoCreateInstance(byref(clsid_enum), None, 1, byref(iid_enum), byref(enum_ptr))
            dev_ptr = c_void_p()
            _com_vtable_call(enum_ptr, 4, HRESULT, c_uint, c_uint, POINTER(c_void_p))(
                enum_ptr, 0, 1, byref(dev_ptr)
            )
            meter_ptr = c_void_p()
            _com_vtable_call(dev_ptr, 3, HRESULT, POINTER(_GUID), c_uint, c_void_p, POINTER(c_void_p))(
                dev_ptr, byref(iid_meter), 1, None, byref(meter_ptr)
            )
            _com_vtable_call(dev_ptr, 2, c_uint)(dev_ptr)
            _com_vtable_call(enum_ptr, 2, c_uint)(enum_ptr)
            self._meter_ptr = meter_ptr
            return True
        except Exception:
            self._meter_ptr = None
            return False

    def is_audio_playing(self) -> bool:
        if sys.platform != "win32":
            return False
        if self._meter_ptr is None and not self._acquire_meter():
            return False
        try:
            peak = c_float()
            _com_vtable_call(self._meter_ptr, 3, HRESULT, POINTER(c_float))(self._meter_ptr, byref(peak))
            return peak.value > self.threshold
        except Exception:
            self._meter_ptr = None
            return False


class GlobalScrollHook:
    """Lightweight Windows WH_MOUSE_LL hook that only sets a flag on mouse wheel scroll."""

    def __init__(self) -> None:
        self._scrolled = False
        self._hook_id = None
        self._proc = None
        self._user32 = ctypes.windll.user32 if sys.platform == "win32" else None
        if self._user32 is not None:
            self._install()

    def _install(self) -> None:
        hook_type = 14  # WH_MOUSE_LL
        wm_mousewheel = 0x020A
        wm_mousehwheel = 0x020E
        hook_proc_type = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

        def callback(n_code: int, w_param: int, l_param: int) -> int:
            if n_code >= 0 and w_param in (wm_mousewheel, wm_mousehwheel):
                self._scrolled = True
            return self._user32.CallNextHookEx(self._hook_id, n_code, w_param, l_param)

        self._proc = hook_proc_type(callback)
        self._user32.SetWindowsHookExW.restype = ctypes.c_void_p
        self._user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        self._user32.CallNextHookEx.restype = ctypes.c_ssize_t
        self._hook_id = self._user32.SetWindowsHookExW(hook_type, self._proc, None, 0)

    def pop_scrolled(self) -> bool:
        val = self._scrolled
        self._scrolled = False
        return val

    def uninstall(self) -> None:
        if self._user32 is not None and self._hook_id:
            self._user32.UnhookWindowsHookEx(self._hook_id)
            self._hook_id = None


class _GUITHREADINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("hwndActive", wintypes.HWND),
        ("hwndFocus", wintypes.HWND),
        ("hwndCapture", wintypes.HWND),
        ("hwndMenuOwner", wintypes.HWND),
        ("hwndMoveSize", wintypes.HWND),
        ("hwndCaret", wintypes.HWND),
        ("rcCaret", wintypes.RECT),
    ]


def get_windows_caret_pos() -> tuple[float, float] | None:
    """Return active Win32 text caret screen coordinates, or None if unavailable."""
    if sys.platform != "win32":
        return None
    user32 = ctypes.windll.user32
    info = _GUITHREADINFO()
    info.cbSize = ctypes.sizeof(_GUITHREADINFO)
    if not user32.GetGUIThreadInfo(0, ctypes.byref(info)):
        return None
    if not info.hwndCaret:
        return None
    pt = wintypes.POINT(info.rcCaret.right, info.rcCaret.bottom)
    if not user32.ClientToScreen(info.hwndCaret, ctypes.byref(pt)):
        return None
    if pt.x == 0 and pt.y == 0:
        return None
    return float(pt.x), float(pt.y)


def get_active_window_top_perch(ignore_hwnd: int, pet_size: int) -> tuple[float, float] | None:
    """Return a perch point on the top edge of the active foreground window, if suitable."""
    if sys.platform != "win32":
        return None
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    if not hwnd or hwnd == ignore_hwnd:
        return None
    if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
        return None

    class_buf = ctypes.create_unicode_buffer(128)
    user32.GetClassNameW(hwnd, class_buf, 128)
    if class_buf.value in _SHELL_CLASSES:
        return None

    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    width = rect.right - rect.left
    if rect.top < 48 or width < 240:
        return None

    perch_x = float(rect.left) + width * 0.72
    perch_y = float(rect.top) - pet_size * 0.35
    return perch_x, perch_y


def format_debug_hud(mode: str, state: str, dx: float, dy: float, fps: float) -> tuple[str, str]:
    """Format debug HUD lines: (state_fps_line, vector_line)."""
    dist = (dx * dx + dy * dy) ** 0.5
    return f"{mode} [{state}] | {fps:.0f} FPS", f"dx:{dx:+.0f} dy:{dy:+.0f} ({dist:.0f}px)"


class DebugOverlayWidget(QWidget):
    """Full-screen transparent click-through HUD for hitbox, dx/dy line, state, and FPS."""

    def __init__(self, screen_geom) -> None:
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setGeometry(screen_geom)
        self._cat_x = 0.0
        self._cat_y = 0.0
        self._cat_size = 96
        self._cursor_x = 0.0
        self._cursor_y = 0.0
        self._mode = "IDLE"
        self._state = "idle"
        self._fps = 60.0

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        apply_windows_click_through(int(self.winId()))

    def update_state(
        self,
        cat_x: float,
        cat_y: float,
        cat_size: int,
        cursor_x: float,
        cursor_y: float,
        mode: str,
        state: str,
        fps: float,
    ) -> None:
        self._cat_x = cat_x
        self._cat_y = cat_y
        self._cat_size = cat_size
        self._cursor_x = cursor_x
        self._cursor_y = cursor_y
        self._mode = mode
        self._state = state
        self._fps = fps
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        ox = self.geometry().x()
        oy = self.geometry().y()
        cx = int(self._cat_x) - ox
        cy = int(self._cat_y) - oy
        tx = int(self._cursor_x) - ox
        ty = int(self._cursor_y) - oy
        half = self._cat_size // 2

        # Cat hitbox
        pen_box = painter.pen()
        pen_box.setColor(QColor(0, 230, 180, 220))
        pen_box.setWidth(2)
        pen_box.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen_box)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(cx - half, cy - half, self._cat_size, self._cat_size)

        # Distance vector line (cat -> cursor)
        pen_line = painter.pen()
        pen_line.setColor(QColor(255, 217, 61, 210))
        pen_line.setWidth(2)
        pen_line.setStyle(Qt.PenStyle.DotLine)
        painter.setPen(pen_line)
        painter.drawLine(cx, cy, tx, ty)
        painter.setBrush(QColor(255, 217, 61, 230))
        painter.drawEllipse(tx - 3, ty - 3, 6, 6)

        dx = self._cursor_x - self._cat_x
        dy = self._cursor_y - self._cat_y
        line1, line2 = format_debug_hud(self._mode, self._state, dx, dy, self._fps)

        # HUD pill beside the cat
        hud_w, hud_h = 225, 42
        hx = cx + half + 10
        if hx + hud_w > self.width() - 8:
            hx = max(8, cx - half - hud_w - 10)
        hy = max(8, min(self.height() - hud_h - 8, cy - hud_h // 2))

        painter.setPen(QColor(0, 230, 180, 220))
        painter.setBrush(QColor(15, 18, 26, 205))
        painter.drawRoundedRect(hx, hy, hud_w, hud_h, 6, 6)

        painter.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        painter.setPen(QColor(0, 230, 180))
        painter.drawText(hx + 8, hy + 4, hud_w - 16, 16, Qt.AlignmentFlag.AlignLeft, line1)
        painter.setPen(QColor(255, 217, 61))
        painter.drawText(hx + 8, hy + 21, hud_w - 16, 16, Qt.AlignmentFlag.AlignLeft, line2)


class LaserDotWidget(QWidget):
    """Click-through glowing red laser dot that follows the cursor."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFixedSize(24, 24)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        apply_windows_click_through(int(self.winId()))

    def move_to_cursor(self, cx: int, cy: int) -> None:
        self.move(cx - 12, cy - 12)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 40, 40, 90))
        painter.drawEllipse(2, 2, 20, 20)
        painter.setBrush(QColor(255, 30, 30, 230))
        painter.drawEllipse(7, 7, 10, 10)
        painter.setBrush(QColor(255, 220, 220, 255))
        painter.drawEllipse(10, 10, 4, 4)


class SpeechBubbleWidget(QWidget):
    """Click-through pixel-style speech bubble shown above the cat."""

    def __init__(self) -> None:
        super().__init__()
        self._text = ""
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFixedSize(210, 44)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        apply_windows_click_through(int(self.winId()))

    def set_message(self, text: str) -> None:
        self._text = text
        self.update()

    def follow(self, cat_x: float, cat_y: float, cat_size: int) -> None:
        bx = max(8, int(cat_x) - self.width() // 2)
        by = max(8, int(cat_y) - cat_size // 2 - self.height() - 4)
        self.move(bx, by)

    def paintEvent(self, event) -> None:  # noqa: N802
        if not self._text:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setPen(QColor(20, 20, 30))
        painter.setBrush(QColor(255, 250, 235))
        painter.drawRect(2, 2, self.width() - 5, self.height() - 12)
        mid = self.width() // 2
        painter.drawRect(mid - 3, self.height() - 10, 6, 4)
        painter.drawRect(mid - 1, self.height() - 6, 3, 3)
        painter.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        painter.drawText(6, 4, self.width() - 12, self.height() - 16, Qt.AlignmentFlag.AlignCenter, self._text)


class MousePreyWidget(QWidget):
    """Click-through scurrying little grey mouse overlay."""

    def __init__(self, mouse_prey: ToyMouse) -> None:
        super().__init__()
        self.mouse_prey = mouse_prey
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFixedSize(32, 20)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        apply_windows_click_through(int(self.winId()))

    def sync_position(self) -> None:
        self.move(int(self.mouse_prey.x) - 16, int(self.mouse_prey.y) - 10)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setPen(Qt.PenStyle.NoPen)
        right = self.mouse_prey.moving_right
        # Tail
        painter.setBrush(QColor(235, 150, 175, 255))
        tx = 2 if right else 22
        painter.drawRect(tx, 11, 8, 2)
        # Grey body
        painter.setBrush(QColor(135, 140, 155, 255))
        bx = 10 if right else 8
        painter.drawRect(bx, 7, 13, 8)
        # Pink ear + nose
        painter.setBrush(QColor(245, 160, 185, 255))
        ex = 18 if right else 10
        nx = 23 if right else 6
        painter.drawRect(ex, 4, 4, 4)
        painter.drawRect(nx, 10, 2, 2)
        # Eye
        painter.setBrush(QColor(20, 20, 28, 255))
        painter.drawRect(20 if right else 10, 9, 2, 2)


class BugWidget(QWidget):
    """Click-through flying mosquito/bug overlay."""

    def __init__(self, bug: DigitalBug) -> None:
        super().__init__()
        self.bug = bug
        self._wing_up = False
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFixedSize(20, 20)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        apply_windows_click_through(int(self.winId()))

    def sync_position(self) -> None:
        self._wing_up = not self._wing_up
        self.move(int(self.bug.x) - 10, int(self.bug.y) - 10)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(210, 235, 255, 210))
        wy = 4 if self._wing_up else 7
        painter.drawRect(5, wy, 4, 4)
        painter.drawRect(11, wy, 4, 4)
        painter.setBrush(QColor(30, 30, 38, 255))
        painter.drawRect(7, 9, 6, 4)
        painter.setBrush(QColor(220, 70, 70, 255))
        painter.drawRect(13, 10, 2, 2)


class PropWidget(QWidget):
    """Click-through small pixel object (cup, ball, plant) pushed off by the cat."""

    def __init__(self, prop: FallingProp) -> None:
        super().__init__()
        self.prop = prop
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFixedSize(32, 32)
        self.move(int(prop.x) - 16, int(prop.y) - 16)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        apply_windows_click_through(int(self.winId()))

    def sync_position(self) -> None:
        self.move(int(self.prop.x) - 16, int(self.prop.y) - 16)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.translate(16, 16)
        painter.rotate(self.prop.angle)
        painter.setPen(QColor(20, 20, 28))
        if self.prop.kind == "cup":
            painter.setBrush(QColor(210, 145, 95))
            painter.drawRect(-7, -6, 13, 13)
            painter.setBrush(QColor(95, 55, 35))
            painter.drawRect(-5, -5, 9, 3)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(6, -3, 3, 6)
        elif self.prop.kind == "ball":
            painter.setBrush(QColor(240, 98, 146))
            painter.drawEllipse(-7, -7, 14, 14)
            painter.setPen(QColor(255, 200, 220))
            painter.drawLine(-4, -3, 4, 3)
        else:  # plant
            painter.setBrush(QColor(195, 110, 65))
            painter.drawRect(-6, 0, 12, 9)
            painter.setBrush(QColor(80, 195, 110))
            painter.drawEllipse(-7, -9, 7, 10)
            painter.drawEllipse(0, -10, 7, 11)


class QuickNoteWidget(QWidget):
    """Interactive floating 3-item quick to-do note toggled by double-clicking tray icon."""

    def __init__(self, notes_path: Path | None = None) -> None:
        super().__init__()
        self.notes_path = notes_path or (Path.home() / ".cat_cats_notes.json")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setFixedSize(268, 172)
        self.setStyleSheet(
            "QWidget { background-color: #1b1e2b; color: #eceff4; border: 1px solid #3b4252; border-radius: 8px; }"
            "QLabel { border: none; font-weight: bold; font-size: 12px; color: #ffd93d; }"
            "QPushButton { border: none; background: transparent; color: #d8dee9; font-weight: bold; font-size: 13px; }"
            "QPushButton:hover { color: #ff6b8b; }"
            "QLineEdit { background: #262a3a; border: 1px solid #3b4252; border-radius: 4px; padding: 3px 6px; font-size: 11px; }"
            "QCheckBox { border: none; }"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 10)
        layout.setSpacing(6)

        header = QHBoxLayout()
        header.addWidget(QLabel("Quick To-Do (Maks 3)"))
        header.addStretch()
        close_btn = QPushButton("×")
        close_btn.setFixedSize(20, 20)
        close_btn.clicked.connect(self.hide)
        header.addWidget(close_btn)
        layout.addLayout(header)

        self._rows: list[tuple[QCheckBox, QLineEdit]] = []
        saved = self._load_notes()
        for idx in range(3):
            row = QHBoxLayout()
            row.setSpacing(6)
            cb = QCheckBox()
            edit = QLineEdit()
            edit.setPlaceholderText(f"Tugas prioritas {idx + 1}...")
            if idx < len(saved):
                cb.setChecked(bool(saved[idx].get("done", False)))
                edit.setText(str(saved[idx].get("text", "")))
            cb.toggled.connect(self._save_notes)
            edit.textChanged.connect(self._save_notes)
            row.addWidget(cb)
            row.addWidget(edit)
            layout.addLayout(row)
            self._rows.append((cb, edit))

        geom = QApplication.primaryScreen().availableGeometry()
        self.move(geom.right() - self.width() - 16, geom.bottom() - self.height() - 16)

    def _load_notes(self) -> list[dict]:
        try:
            if self.notes_path.exists():
                data = json.loads(self.notes_path.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    return data[:3]
        except Exception:
            pass
        return []

    def _save_notes(self) -> None:
        try:
            data = [{"done": cb.isChecked(), "text": edit.text()} for cb, edit in self._rows]
            self.notes_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass


class FallingLetterWidget(QWidget):
    """Click-through overlay widget that renders a slapped letter falling with gravity."""

    def __init__(self, letter: FallingLetter) -> None:
        super().__init__()
        self.letter = letter
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFixedSize(48, 48)
        self.move(int(letter.x) - 24, int(letter.y) - 24)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        apply_windows_click_through(int(self.winId()))

    def sync_position(self) -> None:
        self.move(int(self.letter.x) - 24, int(self.letter.y) - 24)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.translate(24, 24)
        painter.rotate(self.letter.angle)
        font = QFont("Consolas", 20, QFont.Weight.Bold)
        painter.setFont(font)
        # Outline + bright fill for visibility on both light and dark windows
        painter.setPen(QColor(15, 15, 22))
        for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            painter.drawText(-12 + ox, -12 + oy, 24, 24, Qt.AlignmentFlag.AlignCenter, self.letter.char)
        painter.setPen(QColor(255, 217, 61))
        painter.drawText(-12, -12, 24, 24, Qt.AlignmentFlag.AlignCenter, self.letter.char)


class DesktopPet(QWidget):
    """Frameless, always-on-top, click-through overlay window."""

    def __init__(self, assets_dir: Path, character: str = "black", size_px: int = 96) -> None:
        super().__init__()
        self.assets_dir = assets_dir
        self.character = character
        self.size_px = size_px
        self.sprites: dict[str, dict[str, list[QPixmap]]] = {}
        self.frame_counts: dict[str, int] = {}
        self._falling_widgets: list[FallingLetterWidget] = []
        self._prop_widgets: list[PropWidget] = []
        self._active_prop_widget: PropWidget | None = None
        self._laser_widget: LaserDotWidget | None = None
        self._laser_action: QAction | None = None
        self._speech_widget: SpeechBubbleWidget | None = None
        self._quick_note: QuickNoteWidget | None = None
        self._speech_timer = 0.0
        self._bug_widget: BugWidget | None = None
        self._bug_spawn_timer = random.uniform(45.0, 75.0)
        self._mouse_widget: MousePreyWidget | None = None
        self._mouse_spawn_timer = random.uniform(60.0, 95.0)
        self._key_poller = GlobalKeyPoller()
        self._scroll_hook = GlobalScrollHook()
        self._audio_detector = WindowsAudioDetector()
        self._audio_check_elapsed = 0.0
        self._audio_playing = False
        self._perch_check_elapsed = 0.0
        self._perch_pos: tuple[float, float] | None = None
        self._tooltip_elapsed = 0.0
        self.tray: QSystemTrayIcon | None = None
        self._last_tick = time.monotonic()
        self._last_render_sig: tuple[str, int, bool, int, int] | None = None
        self.auto_hide_fullscreen = True
        self._hidden_by_fullscreen = False
        self._fullscreen_check_elapsed = 0.0

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFixedSize(self.size_px, self.size_px)

        screen_geom = QApplication.primaryScreen().availableGeometry()
        self._screen_geom = screen_geom
        corner_x = float(screen_geom.right() - self.size_px // 2 - 16)
        corner_y = float(screen_geom.bottom() - self.size_px // 2 - 8)
        self._screen_width = float(screen_geom.width())
        self._screen_height = float(screen_geom.height())
        self._screen_bottom = float(screen_geom.bottom())
        self.debug_mode = False
        self._debug_overlay: DebugOverlayWidget | None = None
        self._fps_ema = 60.0

        self.machine = PetStateMachine(
            start_x=corner_x,
            start_y=corner_y,
            corner_x=corner_x,
            corner_y=corner_y,
            play_hello_on_start=True,
        )
        self.load_character(character)
        self._sync_window_position()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_tick)
        self.timer.start(16)  # ~60 FPS

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        apply_windows_click_through(int(self.winId()))

    def load_character(self, character: str) -> None:
        self.character = character
        self.machine.is_dog = character in DOG_CHARACTERS
        char_dir = self.assets_dir / character
        self.sprites = {"right": {}, "left": {}}
        self.frame_counts = {}
        flip_transform = QTransform().scale(-1, 1)

        for state in ANIM_STATES:
            right_frames: list[QPixmap] = []
            left_frames: list[QPixmap] = []
            for path in sorted(char_dir.glob(f"{state}_*.png")):
                pix = QPixmap(str(path))
                if not pix.isNull():
                    right_frames.append(pix)
                    left_frames.append(pix.transformed(flip_transform))
            self.sprites["right"][state] = right_frames
            self.sprites["left"][state] = left_frames
            self.frame_counts[state] = len(right_frames)

        # Fallback to idle (or any available PNG) if a custom folder omits optional states
        fallback_right = self.sprites["right"].get("idle") or []
        if not fallback_right:
            for path in sorted(char_dir.glob("*.png")):
                pix = QPixmap(str(path))
                if not pix.isNull():
                    fallback_right = [pix]
                    break
        fallback_left = [p.transformed(flip_transform) for p in fallback_right]
        for state in ANIM_STATES:
            if not self.sprites["right"][state] and fallback_right:
                self.sprites["right"][state] = fallback_right
                self.sprites["left"][state] = fallback_left
                self.frame_counts[state] = len(fallback_right)
        self._last_render_sig = None

    def set_auto_hide_fullscreen(self, enabled: bool) -> None:
        self.auto_hide_fullscreen = enabled
        if not enabled and self._hidden_by_fullscreen:
            self._hidden_by_fullscreen = False
            self.show()

    def set_laser_active(self, enabled: bool) -> None:
        self.machine.laser_active = enabled
        if self._laser_action is not None and self._laser_action.isChecked() != enabled:
            self._laser_action.setChecked(enabled)
        if enabled:
            if self._laser_widget is None:
                self._laser_widget = LaserDotWidget()
            if not self._hidden_by_fullscreen:
                cursor = QCursor.pos()
                self._laser_widget.move_to_cursor(cursor.x(), cursor.y())
                self._laser_widget.show()
        elif self._laser_widget is not None:
            self._laser_widget.hide()

    def set_debug_mode(self, enabled: bool) -> None:
        self.debug_mode = enabled
        if enabled:
            if self._debug_overlay is None:
                self._debug_overlay = DebugOverlayWidget(self._screen_geom)
            if not self._hidden_by_fullscreen:
                self._debug_overlay.show()
        elif self._debug_overlay is not None:
            self._debug_overlay.hide()

    def toggle_quick_note(self) -> None:
        if self._quick_note is None:
            self._quick_note = QuickNoteWidget()
        if self._quick_note.isVisible():
            self._quick_note.hide()
        else:
            self._quick_note.show()
            self._quick_note.raise_()
            self._quick_note.activateWindow()

    def shutdown(self) -> None:
        """Stop timers, unhook global mouse hook, and close all overlays cleanly."""
        self.timer.stop()
        self._scroll_hook.uninstall()
        if self.tray is not None:
            self.tray.hide()
        for w in (
            self._laser_widget,
            self._debug_overlay,
            self._speech_widget,
            self._quick_note,
            self._bug_widget,
            self._mouse_widget,
            *self._falling_widgets,
            *self._prop_widgets,
        ):
            if w is not None:
                w.close()
        self.close()

    def set_pet_size(self, size_px: int) -> None:
        self.size_px = size_px
        self.setFixedSize(size_px, size_px)
        screen_geom = QApplication.primaryScreen().availableGeometry()
        self.machine.corner_x = float(screen_geom.right() - size_px // 2 - 16)
        self.machine.corner_y = float(screen_geom.bottom() - size_px // 2 - 8)
        self._sync_window_position()
        self.update()

    def _sync_window_position(self) -> tuple[int, int]:
        half = self.size_px // 2
        jump_lift = int(self.size_px * 0.14) if self.machine.state == "jump" else 0
        wx = int(self.machine.pos_x) - half
        wy = int(self.machine.pos_y) - half - jump_lift
        self.move(QPoint(wx, wy))
        return wx, wy

    def spawn_digital_bug(self) -> None:
        if self._bug_widget is not None:
            return
        moving_right = random.choice((True, False))
        start_x = 10.0 if moving_right else self._screen_width - 10.0
        start_y = random.uniform(120.0, max(180.0, self._screen_height - 160.0))
        bug = DigitalBug(start_x=start_x, start_y=start_y, moving_right=moving_right)
        self._bug_widget = BugWidget(bug)
        if not self._hidden_by_fullscreen:
            self._bug_widget.show()

    def _despawn_bug(self) -> None:
        if self._bug_widget is not None:
            self._bug_widget.close()
            self._bug_widget.deleteLater()
            self._bug_widget = None

    def spawn_toy_mouse(self) -> None:
        if self._mouse_widget is not None:
            return
        moving_right = random.choice((True, False))
        start_x = 10.0 if moving_right else self._screen_width - 10.0
        start_y = self._screen_bottom - 24.0
        prey = ToyMouse(start_x=start_x, start_y=start_y, moving_right=moving_right)
        self._mouse_widget = MousePreyWidget(prey)
        if not self._hidden_by_fullscreen:
            self._mouse_widget.show()

    def _despawn_mouse_prey(self) -> None:
        if self._mouse_widget is not None:
            self._mouse_widget.close()
            self._mouse_widget.deleteLater()
            self._mouse_widget = None

    def _spawn_falling_letter(self, event: KnockEvent) -> None:
        char = event.char if event.char else random.choice("AEKXZ")
        letter = FallingLetter(
            x=event.x,
            y=event.y,
            char=char,
            push_right=not self.machine.facing_left,
        )
        widget = FallingLetterWidget(letter)
        widget.show()
        self._falling_widgets.append(widget)

    def _on_tick(self) -> None:
        now = time.monotonic()
        dt = min(max(now - self._last_tick, 0.001), 0.05)
        self._last_tick = now

        self._fullscreen_check_elapsed += dt
        if self._fullscreen_check_elapsed >= 0.4:
            self._fullscreen_check_elapsed = 0.0
            fullscreen_active = self.auto_hide_fullscreen and is_foreground_fullscreen(int(self.winId()))
            if fullscreen_active and not self._hidden_by_fullscreen:
                self._hidden_by_fullscreen = True
                self.hide()
                for w in (
                    self._laser_widget,
                    self._debug_overlay,
                    self._speech_widget,
                    self._bug_widget,
                    self._mouse_widget,
                    *self._falling_widgets,
                    *self._prop_widgets,
                ):
                    if w is not None:
                        w.hide()
            elif not fullscreen_active and self._hidden_by_fullscreen:
                self._hidden_by_fullscreen = False
                self.show()
                if self.machine.laser_active and self._laser_widget is not None:
                    self._laser_widget.show()
                if self.debug_mode and self._debug_overlay is not None:
                    self._debug_overlay.show()
                if self._speech_timer > 0.0 and self._speech_widget is not None:
                    self._speech_widget.show()
                if self._bug_widget is not None:
                    self._bug_widget.show()
                if self._mouse_widget is not None:
                    self._mouse_widget.show()
                for widget in self._prop_widgets:
                    widget.show()

        if self._hidden_by_fullscreen:
            return

        self._audio_check_elapsed += dt
        if self.machine.vibe_enabled and self._audio_check_elapsed >= 0.25:
            self._audio_check_elapsed = 0.0
            self._audio_playing = self._audio_detector.is_audio_playing()

        self._perch_check_elapsed += dt
        if self.machine.perch_enabled and self._perch_check_elapsed >= 0.5:
            self._perch_check_elapsed = 0.0
            self._perch_pos = get_active_window_top_perch(int(self.winId()), self.size_px)

        if self.machine.bug_hunter_enabled and self._bug_widget is None and not self.machine.paused:
            self._bug_spawn_timer -= dt
            if self._bug_spawn_timer <= 0.0:
                self._bug_spawn_timer = random.uniform(50.0, 85.0)
                self.spawn_digital_bug()

        bug_pos: tuple[float, float] | None = None
        if self._bug_widget is not None:
            self._bug_widget.bug.step(dt, self._screen_width, self._screen_height)
            if self._bug_widget.bug.alive:
                self._bug_widget.sync_position()
                bug_pos = (self._bug_widget.bug.x, self._bug_widget.bug.y)
            else:
                self._despawn_bug()

        if self.machine.mouse_prey_enabled and self._mouse_widget is None and not self.machine.paused:
            self._mouse_spawn_timer -= dt
            if self._mouse_spawn_timer <= 0.0:
                self._mouse_spawn_timer = random.uniform(60.0, 95.0)
                self.spawn_toy_mouse()

        mouse_prey_pos: tuple[float, float] | None = None
        if self._mouse_widget is not None:
            self._mouse_widget.mouse_prey.step(dt, self._screen_width)
            if self._mouse_widget.mouse_prey.alive:
                self._mouse_widget.sync_position()
                mouse_prey_pos = (self._mouse_widget.mouse_prey.x, self._mouse_widget.mouse_prey.y)
            else:
                self._despawn_mouse_prey()

        cursor = QCursor.pos()
        if self.machine.laser_active and self._laser_widget is not None:
            self._laser_widget.move_to_cursor(cursor.x(), cursor.y())

        key_pressed, typed_char, laser_toggle, copy_triggered, paste_triggered = self._key_poller.poll()
        scrolled = self._scroll_hook.pop_scrolled()
        if laser_toggle:
            self.set_laser_active(not self.machine.laser_active)

        caret_pos = get_windows_caret_pos() if self.machine.mode in ("IDLE", "TYPING", "KNOCK_LETTER") else None

        knock = self.machine.step(
            float(cursor.x()),
            float(cursor.y()),
            dt,
            self.frame_counts,
            key_pressed=key_pressed,
            typed_char=typed_char,
            caret_pos=caret_pos,
            audio_playing=self._audio_playing,
            perch_pos=self._perch_pos,
            bug_pos=bug_pos,
            copy_triggered=copy_triggered,
            paste_triggered=paste_triggered,
            scrolled=scrolled,
            mouse_prey_pos=mouse_prey_pos,
        )
        if knock is not None:
            self._spawn_falling_letter(knock)

        if self.machine.pop_bug_caught():
            self._despawn_bug()
        if self.machine.pop_mouse_caught():
            self._despawn_mouse_prey()

        nudge_ev = self.machine.pop_cursor_nudge()
        if nudge_ev is not None and sys.platform == "win32":
            nx = max(10, min(int(self._screen_width) - 10, cursor.x() + int(nudge_ev.dx)))
            ny = max(10, min(int(self._screen_height) - 10, cursor.y() + int(nudge_ev.dy)))
            ctypes.windll.user32.SetCursorPos(nx, ny)

        prop_spawn = self.machine.pop_prop_spawn()
        if prop_spawn is not None:
            pw = PropWidget(FallingProp(prop_spawn.x, prop_spawn.y, prop_spawn.kind))
            if not self._hidden_by_fullscreen:
                pw.show()
            self._prop_widgets.append(pw)
            self._active_prop_widget = pw

        push_dx, drop_prop = self.machine.pop_prop_action()
        if self._active_prop_widget is not None:
            if push_dx != 0.0:
                self._active_prop_widget.prop.nudge(push_dx)
                self._active_prop_widget.sync_position()
            if drop_prop:
                self._active_prop_widget.prop.start_fall(push_right=True)
                self._active_prop_widget = None

        alive_props: list[PropWidget] = []
        for pw in self._prop_widgets:
            pw.prop.step(dt, self._screen_bottom)
            if pw.prop.alive:
                if pw.prop.falling:
                    pw.sync_position()
                alive_props.append(pw)
            else:
                pw.close()
                pw.deleteLater()
        self._prop_widgets = alive_props

        speech = self.machine.pop_speech_event()
        if speech is not None:
            if self._speech_widget is None:
                self._speech_widget = SpeechBubbleWidget()
            self._speech_widget.set_message(speech.text)
            self._speech_timer = speech.duration
            self._speech_widget.follow(self.machine.pos_x, self.machine.pos_y, self.size_px)
            self._speech_widget.show()

        if self._speech_timer > 0.0 and self._speech_widget is not None:
            self._speech_timer -= dt
            if self._speech_timer <= 0.0:
                self._speech_widget.hide()
            else:
                self._speech_widget.follow(self.machine.pos_x, self.machine.pos_y, self.size_px)

        pomo_event = self.machine.pop_pomodoro_event()
        if pomo_event == "break_started" and self.tray is not None:
            self.tray.showMessage(
                "Waktunya Istirahat!",
                "Kucingmu membawakan kopi hangat. Istirahat sejenak ya!",
                QSystemTrayIcon.MessageIcon.Information,
                5000,
            )
        elif pomo_event == "break_ended" and self.tray is not None:
            self.tray.setToolTip("Cat-Cats Desktop Pet")

        if self.machine.pomodoro_phase is not None and self.tray is not None:
            self._tooltip_elapsed += dt
            if self._tooltip_elapsed >= 1.0:
                self._tooltip_elapsed = 0.0
                mins, secs = divmod(int(self.machine.pomodoro_remaining), 60)
                label = "Fokus" if self.machine.pomodoro_phase == "focus" else "Istirahat"
                self.tray.setToolTip(f"Cat-Cats — {label}: {mins:02d}:{secs:02d}")

        # Update falling letters
        alive_widgets: list[FallingLetterWidget] = []
        for widget in self._falling_widgets:
            widget.letter.step(dt, self._screen_bottom)
            if widget.letter.alive:
                widget.sync_position()
                alive_widgets.append(widget)
            else:
                widget.close()
                widget.deleteLater()
        self._falling_widgets = alive_widgets

        wx, wy = self._sync_window_position()
        sig = (self.machine.state, self.machine.frame_index, self.machine.facing_left, wx, wy)
        if sig != self._last_render_sig:
            self._last_render_sig = sig
            self.update()

        inst_fps = 1.0 / max(dt, 0.001)
        self._fps_ema = self._fps_ema * 0.9 + inst_fps * 0.1
        if self.debug_mode and self._debug_overlay is not None:
            self._debug_overlay.update_state(
                self.machine.pos_x,
                self.machine.pos_y,
                self.size_px,
                float(cursor.x()),
                float(cursor.y()),
                self.machine.mode,
                self.machine.state,
                self._fps_ema,
            )

    def paintEvent(self, event) -> None:  # noqa: N802
        direction = "left" if self.machine.facing_left else "right"
        frames = self.sprites.get(direction, {}).get(self.machine.state, [])
        if not frames:
            return
        idx = self.machine.frame_index % len(frames)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        painter.drawPixmap(0, 0, self.size_px, self.size_px, frames[idx])


def build_tray_icon(app: QApplication, pet: DesktopPet, assets_dir: Path) -> QSystemTrayIcon:
    """Create a clean, grouped Windows system tray icon and control menu."""
    icon_path = get_character_icon(assets_dir, pet.character)
    tray = QSystemTrayIcon(QIcon(str(icon_path)) if icon_path else QIcon(), parent=app)
    tray.setToolTip(f"Cat-Cats v{__version__}")
    pet.tray = tray

    menu = QMenu()
    version_action = QAction(f"Cat-Cats v{__version__}", menu)
    version_action.setEnabled(False)
    menu.addAction(version_action)
    menu.addSeparator()

    pause_action = QAction("Jeda / Lanjutkan", menu)
    pause_action.setCheckable(True)
    pause_action.toggled.connect(lambda checked: setattr(pet.machine, "paused", checked))
    menu.addAction(pause_action)

    # Submenu: Mainan & Aksi cepat
    actions_menu = menu.addMenu("Mainan && Aksi")

    laser_action = QAction("Mainan Laser (Ctrl+Alt+L)", actions_menu)
    laser_action.setCheckable(True)
    laser_action.setChecked(pet.machine.laser_active)
    laser_action.toggled.connect(pet.set_laser_active)
    pet._laser_action = laser_action
    actions_menu.addAction(laser_action)

    spawn_bug_action = QAction("Munculkan Nyamuk", actions_menu)
    spawn_bug_action.triggered.connect(pet.spawn_digital_bug)
    actions_menu.addAction(spawn_bug_action)

    spawn_mouse_action = QAction("Munculkan Tikus", actions_menu)
    spawn_mouse_action.triggered.connect(pet.spawn_toy_mouse)
    actions_menu.addAction(spawn_mouse_action)

    push_obj_action = QAction("Dorong Benda Jatuh", actions_menu)
    push_obj_action.triggered.connect(lambda: pet.machine.start_push_object())
    actions_menu.addAction(push_obj_action)

    sit_cursor_action = QAction("Duduk di Atas Kursor", actions_menu)
    sit_cursor_action.triggered.connect(
        lambda: pet.machine.start_sit_on_cursor(float(QCursor.pos().x()), float(QCursor.pos().y()))
    )
    actions_menu.addAction(sit_cursor_action)

    test_reminder_action = QAction("Tes Pengingat Minum", actions_menu)
    test_reminder_action.triggered.connect(lambda: pet.machine.trigger_time_reminder(0))
    actions_menu.addAction(test_reminder_action)

    test_eye_action = QAction("Tes Pengingat Mata (20-20-20)", actions_menu)
    test_eye_action.triggered.connect(pet.machine.trigger_eye_care)
    actions_menu.addAction(test_eye_action)

    test_stretch_action = QAction("Tes Peregangan (Stretch)", actions_menu)
    test_stretch_action.triggered.connect(pet.machine.trigger_stretch)
    actions_menu.addAction(test_stretch_action)

    quick_note_action = QAction("Catatan Mini (To-Do)", actions_menu)
    quick_note_action.triggered.connect(pet.toggle_quick_note)
    actions_menu.addAction(quick_note_action)

    actions_menu.addSeparator()
    sleep_action = QAction("Tidur Sekarang (ZZZ)", actions_menu)

    def trigger_sleep() -> None:
        pet.machine.force_sleep = True
        pet.machine.mode = "SLEEP"
        pet.machine.set_anim_state("sleep")

    sleep_action.triggered.connect(trigger_sleep)
    actions_menu.addAction(sleep_action)

    # Submenu: Fokus / Pomodoro
    pomo_menu = menu.addMenu("Fokus / Pomodoro")
    pomo_25 = QAction("Mulai Fokus 25 Menit (Istirahat 5 Menit)", pomo_menu)
    pomo_25.triggered.connect(lambda: pet.machine.start_pomodoro(25 * 60, 5 * 60))
    pomo_menu.addAction(pomo_25)

    pomo_50 = QAction("Mulai Fokus 50 Menit (Istirahat 10 Menit)", pomo_menu)
    pomo_50.triggered.connect(lambda: pet.machine.start_pomodoro(50 * 60, 10 * 60))
    pomo_menu.addAction(pomo_50)

    pomo_demo = QAction("Demo Cepat (10 Detik)", pomo_menu)
    pomo_demo.triggered.connect(lambda: pet.machine.start_pomodoro(10, 10))
    pomo_menu.addAction(pomo_demo)

    pomo_menu.addSeparator()
    pomo_stop = QAction("Hentikan Timer", pomo_menu)
    pomo_stop.triggered.connect(
        lambda: (pet.machine.stop_pomodoro(), tray.setToolTip("Cat-Cats Desktop Pet"))
    )
    pomo_menu.addAction(pomo_stop)

    # Submenu: Pengaturan Fitur
    settings_menu = menu.addMenu("Pengaturan Fitur")
    toggles = [
        ("Auto-Hide saat Fullscreen", pet.auto_hide_fullscreen, pet.set_auto_hide_fullscreen),
        ("Mode VIBE (Dengerin Musik)", pet.machine.vibe_enabled, lambda c: setattr(pet.machine, "vibe_enabled", c)),
        ("Duduk di Atas Jendela Aktif", pet.machine.perch_enabled, lambda c: setattr(pet.machine, "perch_enabled", c)),
        ("Kostum && Mood Otomatis (Pagi/Malam)", pet.machine.auto_mood_enabled, lambda c: setattr(pet.machine, "auto_mood_enabled", c)),
        ("Nyamuk Digital (Bug Hunter)", pet.machine.bug_hunter_enabled, lambda c: setattr(pet.machine, "bug_hunter_enabled", c)),
        ("Main Bola Benang saat Scroll", pet.machine.yarn_on_scroll_enabled, lambda c: setattr(pet.machine, "yarn_on_scroll_enabled", c)),
        ("Ngejar Tikus", pet.machine.mouse_prey_enabled, lambda c: setattr(pet.machine, "mouse_prey_enabled", c)),
        ("Pengingat Waktu && Minum", pet.machine.reminders_enabled, lambda c: setattr(pet.machine, "reminders_enabled", c)),
        ("Pengingat Mata (20-20-20)", pet.machine.eyecare_enabled, lambda c: setattr(pet.machine, "eyecare_enabled", c)),
        ("Pengingat Peregangan (Stretch)", pet.machine.stretch_enabled, lambda c: setattr(pet.machine, "stretch_enabled", c)),
        ("Keisengan Kucing (Geser/Dorong)", pet.machine.chaos_mischief_enabled, lambda c: setattr(pet.machine, "chaos_mischief_enabled", c)),
        ("Chat Huruf saat Mengetik", pet.machine.typing_chat_enabled, lambda c: setattr(pet.machine, "typing_chat_enabled", c)),
        ("Mode Debug / Hitbox", pet.debug_mode, pet.set_debug_mode),
    ]
    for label, initial, callback in toggles:
        act = QAction(label, settings_menu)
        act.setCheckable(True)
        act.setChecked(initial)
        act.toggled.connect(callback)
        settings_menu.addAction(act)

    menu.addSeparator()

    char_menu = menu.addMenu("Ganti Karakter")

    def populate_char_menu() -> None:
        char_menu.clear()
        char_group = QActionGroup(char_menu)
        char_group.setExclusive(True)
        for key, label in discover_characters(assets_dir).items():
            act = QAction(label, char_menu)
            act.setCheckable(True)
            act.setChecked(key == pet.character)

            def on_select(_checked: bool, k: str = key) -> None:
                pet.load_character(k)
                new_icon = get_character_icon(assets_dir, k)
                if new_icon is not None:
                    tray.setIcon(QIcon(str(new_icon)))

            act.triggered.connect(on_select)
            char_group.addAction(act)
            char_menu.addAction(act)

    populate_char_menu()
    char_menu.aboutToShow.connect(populate_char_menu)

    size_menu = menu.addMenu("Ukuran")
    size_group = QActionGroup(size_menu)
    size_group.setExclusive(True)
    for label, px in SIZES.items():
        act = QAction(label, size_menu)
        act.setCheckable(True)
        act.setChecked(px == pet.size_px)
        act.triggered.connect(lambda _checked, s=px: pet.set_pet_size(s))
        size_group.addAction(act)
        size_menu.addAction(act)

    menu.addSeparator()
    quit_action = QAction("Keluar", menu)
    quit_action.triggered.connect(lambda: (pet.shutdown(), app.quit()))
    menu.addAction(quit_action)

    tray.setContextMenu(menu)
    tray.activated.connect(
        lambda reason: pet.toggle_quick_note() if reason == QSystemTrayIcon.ActivationReason.DoubleClick else None
    )
    tray.show()
    return tray


def _resource_root() -> Path:
    """Return base directory for bundled assets (supports PyInstaller _MEIPASS)."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).parent))


def main() -> int:
    assets_dir = _resource_root() / "assets"
    if not (assets_dir / "black" / "stretch_0.png").exists():
        from generate_sprites import build_sprites

        build_sprites(assets_dir)

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    pet = DesktopPet(assets_dir=assets_dir, character="black", size_px=96)
    tray = build_tray_icon(app, pet, assets_dir)
    app.aboutToQuit.connect(pet.shutdown)
    pet.show()
    app._tray = tray  # type: ignore[attr-defined]
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
