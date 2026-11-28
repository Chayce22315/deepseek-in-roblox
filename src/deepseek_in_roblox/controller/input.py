"""Bounded, ordinary keyboard and mouse input for the Roblox desktop client."""

from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes

from .windows import RobloxWindowError, WindowsWindowManager


class ControllerError(RuntimeError):
    """Raised when a requested desktop action is invalid or unavailable."""


_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", _PTR),
    ]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", _PTR),
    ]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", _MOUSEINPUT),
        ("ki", _KEYBDINPUT),
        ("hi", _HARDWAREINPUT),
    ]


class _INPUT(ctypes.Structure):
    _anonymous_ = ("union",)
    _fields_ = [
        ("type", wintypes.DWORD),
        ("union", _INPUT_UNION),
    ]


_INPUT_MOUSE = 0
_INPUT_KEYBOARD = 1

_KEYEVENTF_KEYUP = 0x0002
_KEYEVENTF_UNICODE = 0x0004
_KEYEVENTF_SCANCODE = 0x0008

_MOUSEEVENTF_MOVE = 0x0001
_MOUSEEVENTF_RIGHTDOWN = 0x0008
_MOUSEEVENTF_RIGHTUP = 0x0010
_MOUSEEVENTF_WHEEL = 0x0800

_MAPVK_VK_TO_VSC = 0

_VK = {
    "w": 0x57,
    "a": 0x41,
    "s": 0x53,
    "d": 0x44,
    "space": 0x20,
    "/": 0xBF,
    "enter": 0x0D,
    "e": 0x45,
    "1": 0x31,
    "2": 0x32,
    "3": 0x33,
}

_DIRECTION_KEYS = {
    "forward": "w",
    "backward": "s",
    "left": "a",
    "right": "d",
}


class RobloxController:
    """Send short, allow-listed inputs to a focused Roblox client window.

    No game memory, process injection, remote code execution, or Roblox internals
    are used. Inputs are sent through the normal Windows desktop input system.
    """

    MAX_MOVE_SECONDS = 1.5
    MAX_LOOK_PIXELS = 450
    MAX_ZOOM_STEPS = 30
    MAX_CHAT_CHARS = 180
    CHAT_COOLDOWN_SECONDS = 2.0

    def __init__(self) -> None:
        if os.name != "nt":
            raise ControllerError("the desktop controller currently supports windows only")

        self._windows = WindowsWindowManager()
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._user32.SendInput.argtypes = [
            wintypes.UINT,
            ctypes.POINTER(_INPUT),
            ctypes.c_int,
        ]
        self._user32.SendInput.restype = wintypes.UINT
        self._user32.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
        self._user32.MapVirtualKeyW.restype = wintypes.UINT
        self._user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
        self._user32.SetCursorPos.restype = wintypes.BOOL

        self._held_keys: set[str] = set()
        self._right_mouse_down = False
        self._last_chat_sent = 0.0

    def focus_roblox(self):
        """Bring Roblox forward. This is explicit because it changes focus."""
        return self._windows.focus_roblox()

    def _require_focus(self):
        try:
            return self._windows.require_roblox_focused()
        except RobloxWindowError as error:
            raise ControllerError(str(error)) from error

    def _send(self, event: _INPUT) -> None:
        sent = self._user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(_INPUT))
        if sent != 1:
            raise ctypes.WinError(ctypes.get_last_error())

    def _key_event(self, key: str, *, key_up: bool = False) -> None:
        normalized = key.casefold()
        if normalized not in _VK:
            raise ControllerError(f"unsupported key: {key}")

        virtual_key = _VK[normalized]
        scan_code = self._user32.MapVirtualKeyW(
            virtual_key, _MAPVK_VK_TO_VSC
        )
        flags = _KEYEVENTF_SCANCODE
        if key_up:
            flags |= _KEYEVENTF_KEYUP

        event = _INPUT(
            type=_INPUT_KEYBOARD,
            ki=_KEYBDINPUT(
                wVk=0,
                wScan=scan_code,
                dwFlags=flags,
                time=0,
                dwExtraInfo=0,
            ),
        )
        self._send(event)

    def _press(self, key: str, hold_seconds: float = 0.045) -> None:
        self._key_event(key)
        self._held_keys.add(key.casefold())
        try:
            time.sleep(hold_seconds)
        finally:
            self._key_event(key, key_up=True)
            self._held_keys.discard(key.casefold())

    def _mouse_event(
        self,
        *,
        dx: int = 0,
        dy: int = 0,
        data: int = 0,
        flags: int,
    ) -> None:
        event = _INPUT(
            type=_INPUT_MOUSE,
            mi=_MOUSEINPUT(
                dx=dx,
                dy=dy,
                mouseData=data,
                dwFlags=flags,
                time=0,
                dwExtraInfo=0,
            ),
        )
        self._send(event)

    def _type_text(self, text: str) -> None:
        """Type unicode text into the focused Roblox chat entry."""
        for character in text:
            # KEYEVENTF_UNICODE takes UTF-16 code units in wScan.
            encoded = character.encode("utf-16-le")
            for offset in range(0, len(encoded), 2):
                code_unit = int.from_bytes(encoded[offset : offset + 2], "little")
                down = _INPUT(
                    type=_INPUT_KEYBOARD,
                    ki=_KEYBDINPUT(
                        wVk=0,
                        wScan=code_unit,
                        dwFlags=_KEYEVENTF_UNICODE,
                        time=0,
                        dwExtraInfo=0,
                    ),
                )
                up = _INPUT(
                    type=_INPUT_KEYBOARD,
                    ki=_KEYBDINPUT(
                        wVk=0,
                        wScan=code_unit,
                        dwFlags=_KEYEVENTF_UNICODE | _KEYEVENTF_KEYUP,
                        time=0,
                        dwExtraInfo=0,
                    ),
                )
                self._send(down)
                self._send(up)
            time.sleep(0.002)

    def move(self, direction: str, duration: float = 0.5) -> None:
        """Hold one movement key briefly, then always release it."""
        self._require_focus()
        normalized = direction.casefold()
        if normalized not in _DIRECTION_KEYS:
            raise ControllerError(
                "direction must be forward, backward, left, or right"
            )
        if not 0.05 <= duration <= self.MAX_MOVE_SECONDS:
            raise ControllerError(
                f"movement duration must be between 0.05 and {self.MAX_MOVE_SECONDS} seconds"
            )

        key = _DIRECTION_KEYS[normalized]
        self._key_event(key)
        self._held_keys.add(key)
        try:
            time.sleep(duration)
        finally:
            self._key_event(key, key_up=True)
            self._held_keys.discard(key)

    def jump(self) -> None:
        self._require_focus()
        self._press("space")

    def interact(self) -> None:
        self._require_focus()
        self._press("e")

    def equip(self, slot: int) -> None:
        self._require_focus()
        if slot not in (1, 2, 3):
            raise ControllerError("only equipment slots 1, 2, and 3 are allowed")
        self._press(str(slot))

    def open_chat(self) -> None:
        self._require_focus()
        self._press("/")

    def send_chat_message(self, message: str) -> None:
        """Type a short message using Roblox's normal chat interface."""
        self._require_focus()
        text = message.strip()
        if not text:
            raise ControllerError("chat message cannot be empty")
        if len(text) > self.MAX_CHAT_CHARS:
            raise ControllerError(
                f"chat messages are limited to {self.MAX_CHAT_CHARS} characters"
            )
        if "\n" in text or "\r" in text:
            raise ControllerError("chat messages must be a single line")

        now = time.monotonic()
        remaining = self.CHAT_COOLDOWN_SECONDS - (now - self._last_chat_sent)
        if remaining > 0:
            raise ControllerError(
                f"chat cooldown active; wait {remaining:.1f} more seconds"
            )

        self._press("/")
        time.sleep(0.12)
        self._type_text(text)
        time.sleep(0.06)
        self._press("enter")
        self._last_chat_sent = time.monotonic()

    def zoom_to_first_person(self, steps: int = 24) -> None:
        """Move the cursor to the game center and scroll forward to zoom in."""
        window = self._require_focus()
        if not 1 <= steps <= self.MAX_ZOOM_STEPS:
            raise ControllerError(
                f"zoom steps must be between 1 and {self.MAX_ZOOM_STEPS}"
            )

        center_x = window.left + window.width // 2
        center_y = window.top + window.height // 2
        if not self._user32.SetCursorPos(center_x, center_y):
            raise ctypes.WinError(ctypes.get_last_error())

        for _ in range(steps):
            # One standard Windows wheel notch toward the screen.
            self._mouse_event(data=120, flags=_MOUSEEVENTF_WHEEL)
            time.sleep(0.015)

    def look(self, dx: int, dy: int) -> None:
        """Rotate the camera with right mouse held while moving the cursor."""
        self._require_focus()
        if abs(dx) > self.MAX_LOOK_PIXELS or abs(dy) > self.MAX_LOOK_PIXELS:
            raise ControllerError(
                f"camera movement is limited to +/-{self.MAX_LOOK_PIXELS} pixels per action"
            )

        self._mouse_event(flags=_MOUSEEVENTF_RIGHTDOWN)
        self._right_mouse_down = True
        try:
            time.sleep(0.04)
            self._mouse_event(dx=dx, dy=dy, flags=_MOUSEEVENTF_MOVE)
            time.sleep(0.04)
        finally:
            self._mouse_event(flags=_MOUSEEVENTF_RIGHTUP)
            self._right_mouse_down = False

    def emergency_stop(self) -> None:
        """Release any inputs held by this controller."""
        for key in tuple(self._held_keys):
            try:
                self._key_event(key, key_up=True)
            finally:
                self._held_keys.discard(key)

        if self._right_mouse_down:
            self._mouse_event(flags=_MOUSEEVENTF_RIGHTUP)
            self._right_mouse_down = False
