"""Capture the focused Roblox client and ask the free router to inspect it."""

from __future__ import annotations

import json

from ..config import ConfigurationError, load_settings
from ..controller.input import RobloxController
from ..controller.windows import RobloxWindowError
from .capture import RobloxScreenCapture
from .observer import VisionObserver


def main() -> None:
    print("deepseekgotfluffed1 / visual inspection")
    print("this captures the Roblox client and sends one screenshot to OpenRouter.")
    try:
        settings = load_settings()
        controller = RobloxController()
        controller.focus_roblox()
        controller.open_chat()
        screenshot = RobloxScreenCapture().capture_jpeg()
        observation = VisionObserver(settings).inspect(screenshot)
    except Exception as error:
        print(f"inspection failed ({type(error).__name__}): {error}")
        return

    print(json.dumps(observation.to_dict(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
