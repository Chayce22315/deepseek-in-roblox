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
    """Find and optionally foreground the real Roblox Player process window."""

    _ALLOWED_PROCESS_NAMES = {
        "robloxplayerbeta.exe",
        "roblox.exe",
    }

    def __init__(self) -> None:
        if os.name != "nt":
            raise RobloxWindowError("the desktop controller currently supports windows only")

        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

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
        self._user32.GetWindowThreadProcessId.argtypes = [
            wintypes.HWND,
            ctypes.POINTER(wintypes.DWORD),
        ]
        self._user32.GetWindowThreadProcessId.restype = wintypes.DWORD

        self._kernel32.OpenProcess.argtypes = [
            wintypes.DWORD,
            wintypes.BOOL,
            wintypes.DWORD,
        ]
        self._kernel32.OpenProcess.restype = wintypes.HANDLE
        self._kernel32.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE,
            wintypes.DWORD,
            wintypes.LPWSTR,
            ctypes.POINTER(wintypes.DWORD),
        ]
        self._kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
        self._kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        self._kernel32.CloseHandle.restype = wintypes.BOOL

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

    def _process_name(self, handle: int) -> str:
        """Return the executable name owning a window, or an empty string."""
        pid = wintypes.DWORD()
        self._user32.GetWindowThreadProcessId(
            wintypes.HWND(handle),
            ctypes.byref(pid),
        )
        if not pid.value:
            return ""

        process = self._kernel32.OpenProcess(0x1000, False, pid.value)
        if not process:
            return ""

        try:
            buffer = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(len(buffer))
            success = self._kernel32.QueryFullProcessImageNameW(
                process,
                0,
                buffer,
                ctypes.byref(size),
            )
            if not success:
                return ""
            return os.path.basename(buffer.value).casefold()
        finally:
            self._kernel32.CloseHandle(process)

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
        """Return visible windows owned by Roblox Player, excluding Studio/browser tabs."""
        found: list[WindowInfo] = []

        def visit(hwnd: int, _lparam: int) -> bool:
            handle = int(hwnd)
            native_handle = wintypes.HWND(handle)

            if not self._user32.IsWindowVisible(native_handle):
                return True
            if self._user32.IsIconic(native_handle):
                return True

            title = self._title(handle)
            if "roblox" not in title.casefold() or "studio" in title.casefold():
                return True

            process_name = self._process_name(handle)
            if process_name not in self._ALLOWED_PROCESS_NAMES:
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
        """Find the largest visible Roblox Player window."""
        windows = self.find_roblox_windows()
        if not windows:
            raise RobloxWindowError(
                "no visible Roblox Player window found. open the Roblox desktop game client first."
            )
        return windows[0]

    def foreground_window_handle(self) -> int:
        handle = self._user32.GetForegroundWindow()
        return int(handle) if handle else 0

    def foreground_window_title(self) -> str:
        handle = self.foreground_window_handle()
        if not handle:
            return ""
        return self._title(handle)

    def require_roblox_focused(self) -> WindowInfo:
        """Return the Roblox window only when that exact window owns focus."""
        window = self.find_roblox_window()
        if self.foreground_window_handle() != window.handle:
            raise RobloxWindowError(
                "Roblox Player is not the focused window. click the game window "
                "and retry; input is never sent to a browser or another app."
            )
        return window

    def focus_roblox(self) -> WindowInfo:
        """Bring the visible Roblox Player window to the foreground, then verify it."""
        window = self.find_roblox_window()
        hwnd = wintypes.HWND(window.handle)

        # SW_RESTORE also restores a minimized window.
        self._user32.ShowWindow(hwnd, 9)
        self._user32.SetForegroundWindow(hwnd)
        time.sleep(0.2)

        if self.foreground_window_handle() != window.handle:
            raise RobloxWindowError(
                "windows did not allow Roblox Player to take focus. "
                "click the game window manually and retry."
            )
        return self.find_roblox_window()
