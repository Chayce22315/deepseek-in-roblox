"""Windows Roblox window discovery and focus checks."""

from __future__ import annotations

import ctypes
import os
import time
from dataclasses import dataclass
from ctypes import wintypes


class RobloxWindowError(RuntimeError):
    """Raised when the Roblox desktop window cannot be located or focused."""


@dataclass(frozen=True)
class WindowInfo:
    handle: int
    title: str
    left: int
    top: int
    width: int
    height: int

    @property
    def area(self) -> int:
        return self.width * self.height


class WindowsWindowManager:
    """Find and optionally foreground the normal Roblox desktop window."""

    def __init__(self) -> None:
        if os.name != "nt":
            raise RobloxWindowError("the desktop controller currently supports windows only")

        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._user32.GetForegroundWindow.restype = wintypes.HWND
        self._user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
        self._user32.GetWindowTextLengthW.restype = ctypes.c_int
        self._user32.GetWindowTextW.argtypes = [
            wintypes.HWND,
            wintypes.LPWSTR,
            ctypes.c_int,
        ]
        self._user32.GetWindowTextW.restype = ctypes.c_int
        self._user32.IsWindowVisible.argtypes = [wintypes.HWND]
        self._user32.IsWindowVisible.restype = wintypes.BOOL
        self._user32.IsIconic.argtypes = [wintypes.HWND]
        self._user32.IsIconic.restype = wintypes.BOOL
        self._user32.GetClientRect.argtypes = [
            wintypes.HWND,
            ctypes.POINTER(wintypes.RECT),
        ]
        self._user32.GetClientRect.restype = wintypes.BOOL
        self._user32.ClientToScreen.argtypes = [
            wintypes.HWND,
            ctypes.POINTER(wintypes.POINT),
        ]
        self._user32.ClientToScreen.restype = wintypes.BOOL
        self._user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        self._user32.ShowWindow.restype = wintypes.BOOL
        self._user32.SetForegroundWindow.argtypes = [wintypes.HWND]
        self._user32.SetForegroundWindow.restype = wintypes.BOOL

        self._enum_proc_type = ctypes.WINFUNCTYPE(
            wintypes.BOOL, wintypes.HWND, wintypes.LPARAM
        )
        self._user32.EnumWindows.argtypes = [
            self._enum_proc_type,
            wintypes.LPARAM,
        ]
        self._user32.EnumWindows.restype = wintypes.BOOL

    def _title(self, handle: int) -> str:
        hwnd = wintypes.HWND(handle)
        length = self._user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ""
        buffer = ctypes.create_unicode_buffer(length + 1)
        self._user32.GetWindowTextW(hwnd, buffer, len(buffer))
        return buffer.value.strip()

    def _client_bounds(self, handle: int) -> tuple[int, int, int, int] | None:
        hwnd = wintypes.HWND(handle)
        rect = wintypes.RECT()
        if not self._user32.GetClientRect(hwnd, ctypes.byref(rect)):
            return None

        origin = wintypes.POINT(0, 0)
        if not self._user32.ClientToScreen(hwnd, ctypes.byref(origin)):
            return None

        width = rect.right - rect.left
        height = rect.bottom - rect.top
        if width <= 0 or height <= 0:
            return None

        return origin.x, origin.y, width, height

    def find_roblox_windows(self) -> list[WindowInfo]:
        """Return visible, non-minimized top-level windows titled Roblox."""
        found: list[WindowInfo] = []

        def visit(hwnd: int, _lparam: int) -> bool:
            handle = int(hwnd)
            if not self._user32.IsWindowVisible(wintypes.HWND(handle)):
                return True
            if self._user32.IsIconic(wintypes.HWND(handle)):
                return True

            title = self._title(handle)
            if "roblox" not in title.casefold():
                return True

            bounds = self._client_bounds(handle)
            if bounds is None:
                return True

            left, top, width, height = bounds
            found.append(
                WindowInfo(
                    handle=handle,
                    title=title,
                    left=left,
                    top=top,
                    width=width,
                    height=height,
                )
            )
            return True

        callback = self._enum_proc_type(visit)
        self._user32.EnumWindows(callback, 0)
        return sorted(found, key=lambda window: window.area, reverse=True)

    def find_roblox_window(self) -> WindowInfo:
        """Find the largest visible Roblox window."""
        windows = self.find_roblox_windows()
        if not windows:
            raise RobloxWindowError(
                "no visible Roblox window found. open the Roblox desktop client first."
            )
        return windows[0]

    def foreground_window_title(self) -> str:
        handle = self._user32.GetForegroundWindow()
        if not handle:
            return ""
        return self._title(int(handle))

    def require_roblox_focused(self) -> WindowInfo:
        """Return the Roblox window only when it currently owns foreground focus."""
        active_title = self.foreground_window_title()
        if "roblox" not in active_title.casefold():
            raise RobloxWindowError(
                "Roblox is not the focused window. click the Roblox game window "
                "and retry; input is intentionally not sent to other apps."
            )
        return self.find_roblox_window()

    def focus_roblox(self) -> WindowInfo:
        """Bring the visible Roblox window to the foreground, then verify focus."""
        window = self.find_roblox_window()
        hwnd = wintypes.HWND(window.handle)

        # SW_RESTORE also restores a minimized window.
        self._user32.ShowWindow(hwnd, 9)
        self._user32.SetForegroundWindow(hwnd)
        time.sleep(0.2)

        active_title = self.foreground_window_title()
        if "roblox" not in active_title.casefold():
            raise RobloxWindowError(
                "windows did not allow the Roblox window to take focus. "
                "click Roblox manually and retry."
            )
        return self.find_roblox_window()
