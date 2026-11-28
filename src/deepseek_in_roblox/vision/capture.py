"""Capture the visible Roblox client window for visual inspection."""

from __future__ import annotations

from io import BytesIO

import mss
from PIL import Image

from ..controller.windows import WindowsWindowManager


class CaptureError(RuntimeError):
    """Raised when the Roblox window cannot be captured."""


class RobloxScreenCapture:
    """Capture the focused Roblox client without writing screenshots to disk."""

    def __init__(self) -> None:
        self._windows = WindowsWindowManager()

    def capture_jpeg(self, max_width: int = 1280, quality: int = 78) -> bytes:
        """Return a compressed JPEG screenshot of the Roblox client area."""
        window = self._windows.require_roblox_focused()
        region = {
            "left": window.left,
            "top": window.top,
            "width": window.width,
            "height": window.height,
        }

        try:
            with mss.mss() as screen:
                shot = screen.grab(region)
            image = Image.frombytes("RGB", shot.size, shot.rgb)

            if image.width > max_width:
                new_height = max(1, round(image.height * max_width / image.width))
                image = image.resize(
                    (max_width, new_height),
                    Image.Resampling.LANCZOS,
                )

            buffer = BytesIO()
            image.save(buffer, format="JPEG", quality=quality, optimize=True)
            return buffer.getvalue()
        except Exception as error:
            raise CaptureError(f"could not capture the Roblox window: {error}") from error
