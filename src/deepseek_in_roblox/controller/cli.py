"""Small command-line test harness for the Roblox desktop controls."""

from __future__ import annotations

import argparse
import sys

from .input import ControllerError, RobloxController
from .windows import RobloxWindowError, WindowsWindowManager


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="deepseek-roblox-control",
        description="Send one bounded input action to the normal Roblox desktop client.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("status", help="find the visible Roblox window")

    move = commands.add_parser("move", help="move briefly")
    move.add_argument("direction", choices=("forward", "backward", "left", "right"))
    move.add_argument("seconds", type=float, nargs="?", default=0.4)

    commands.add_parser("jump", help="jump once")
    commands.add_parser("interact", help="press E once")

    equip = commands.add_parser("equip", help="equip slot 1, 2, or 3")
    equip.add_argument("slot", type=int, choices=(1, 2, 3))

    zoom = commands.add_parser("zoom", help="zoom toward first person")
    zoom.add_argument("steps", type=int, nargs="?", default=24)

    look = commands.add_parser("look", help="rotate the camera while holding right mouse")
    look.add_argument("dx", type=int)
    look.add_argument("dy", type=int)

    chat = commands.add_parser("chat", help="send one line through Roblox's normal chat")
    chat.add_argument("message", nargs="+")
    return parser


def main() -> None:
    args = _parser().parse_args()

    if args.command == "status":
        try:
            window = WindowsWindowManager().find_roblox_window()
        except RobloxWindowError as error:
            print(f"roblox window not found: {error}")
            raise SystemExit(1) from error

        print(f"found: {window.title}")
        print(f"client area: {window.width}x{window.height} at ({window.left}, {window.top})")
        print("status only; no keyboard or mouse input was sent.")
        return

    controller = RobloxController()
    try:
        controller.focus_roblox()

        if args.command == "move":
            controller.move(args.direction, args.seconds)
        elif args.command == "jump":
            controller.jump()
        elif args.command == "interact":
            controller.interact()
        elif args.command == "equip":
            controller.equip(args.slot)
        elif args.command == "zoom":
            controller.zoom_to_first_person(args.steps)
        elif args.command == "look":
            controller.look(args.dx, args.dy)
        elif args.command == "chat":
            controller.send_chat_message(" ".join(args.message))

        print(f"completed: {args.command}")
    except (ControllerError, RobloxWindowError, OSError) as error:
        controller.emergency_stop()
        print(f"controller error: {error}", file=sys.stderr)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
