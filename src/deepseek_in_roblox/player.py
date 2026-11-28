"""Bounded autonomous gameplay through normal Windows input and visual observation."""

from __future__ import annotations

import argparse
import time
from collections import deque

from openai import APIStatusError

from .config import ConfigurationError, load_settings
from .control_commands import select_user_command
from .controller.input import ControllerError, RobloxController
from .controller.windows import RobloxWindowError
from .vision.capture import RobloxScreenCapture
from .vision.observer import VisionObserver, TargetChatMessage
from .vision.planner import GameDecision, GamePlanner, PlannedAction


class RobloxPlayerAgent:
    """Observe the game and execute one validated action per model decision."""

    def __init__(
        self,
        *,
        goal: str,
        interval: float,
        max_steps: int,
        auto_chat: bool,
    ) -> None:
        settings = load_settings()
        self._controller = RobloxController()
        self._capture_screen = RobloxScreenCapture()
        self._baseline_observer = VisionObserver(settings)
        self._planner = GamePlanner(settings)
        self._goal = goal
        self._interval = max(1.0, interval)
        self._max_steps = max_steps
        self._auto_chat = auto_chat
        self._seen: set[tuple[str, str]] = set()
        self._seen_order: deque[tuple[str, str]] = deque()
        self._events: deque[str] = deque(maxlen=6)
        self._active_user_instruction: str | None = None
        self._user_stopped = False

    @staticmethod
    def _key(message: TargetChatMessage) -> tuple[str, str]:
        return (
            message.username.strip().casefold(),
            " ".join(message.text.casefold().split()),
        )

    def _remember(self, message: TargetChatMessage) -> bool:
        key = self._key(message)
        if key in self._seen:
            return False
        self._seen.add(key)
        self._seen_order.append(key)
        while len(self._seen_order) > 400:
            self._seen.discard(self._seen_order.popleft())
        return True

    def _execute_action(self, action: PlannedAction) -> str:
        """Execute one action only; all input is bounded by the controller."""
        kind = action.kind

        if kind == "move":
            assert action.direction is not None and action.seconds is not None
            self._controller.move(action.direction, action.seconds)
            return f"moved {action.direction} for {action.seconds:.1f}s"

        if kind == "jump":
            self._controller.jump()
            return "jumped"

        if kind == "interact":
            self._controller.interact()
            return "pressed E to interact"

        if kind == "equip":
            assert action.slot is not None
            self._controller.equip(action.slot)
            return f"equipped slot {action.slot}"

        if kind == "look":
            assert action.dx is not None and action.dy is not None
            self._controller.look(action.dx, action.dy)
            return f"looked by dx={action.dx}, dy={action.dy}"

        if kind == "zoom":
            assert action.steps is not None
            self._controller.zoom_to_first_person(action.steps)
            return f"zoomed in by {action.steps} wheel steps"

        seconds = action.seconds if action.seconds is not None else 1.5
        time.sleep(seconds)
        return f"waited {seconds:.1f}s"

    def _handle_reply(
        self,
        decision: GameDecision,
        new_messages: list[TargetChatMessage],
    ) -> None:
        if decision.say is None:
            return

        # A reply must correspond to a newly visible, allow-listed chat message.
        new_senders = {message.username.casefold() for message in new_messages}
        if decision.say.reply_to.casefold() not in new_senders:
            return

        text = " ".join(decision.say.text.split()).strip()
        if not text:
            return

        print(f"draft reply to {decision.say.reply_to}: {text}")

        if not self._auto_chat:
            try:
                approved = input("send this reply in Roblox? [y/N] ").strip().casefold()
            except EOFError:
                print("reply not sent.")
                return
            if approved not in {"y", "yes"}:
                print("reply not sent.")
                return

        self._controller.focus_roblox()
        self._controller.send_chat_message(text)
        print("reply sent through Roblox's normal chat UI.")

    def run(self) -> None:
        print("deepseekgotfluffed1 / autonomous player")
        print(f"goal: {self._goal}")
        print(f"decision interval: {self._interval:.1f}s")
        print(f"maximum steps: {'unlimited' if self._max_steps == 0 else self._max_steps}")
        print(f"chat replies: {'automatic' if self._auto_chat else 'approval required'}")
        print("chat commands: enabled for myrival* and iamtimmyinaalt*")
        print("quick mode: shorter pause between decisions; free-model response time still varies")
        print()
        print("before starting:")
        print("- make sure DeepseekGotFluffed is inside the private server.")
        print("- open the Roblox chat panel with /, then click the game area so chat input is not focused.")
        print("- leave Roblox visible and do not use the keyboard/mouse while the agent is running.")
        print("- press ctrl+c in this terminal to stop the agent.")

        try:
            input("press enter here when ready...")
        except (EOFError, KeyboardInterrupt):
            print("\nagent cancelled before launch.")
            return

        print("checking Roblox Player...")
        self._controller.focus_roblox()

        try:
            # Baseline existing chat so the agent does not answer old messages.
            print("reading the current screen and establishing a chat baseline...")
            first_screenshot = self._capture_screen.capture_jpeg()
            baseline = self._baseline_observer.inspect(first_screenshot)
            for message in baseline.target_chat_messages:
                self._remember(message)
            print(
                f"baseline complete: {len(baseline.target_chat_messages)} "
                "existing target message(s) ignored."
            )

            step = 0
            while self._max_steps == 0 or step < self._max_steps:
                step += 1
                try:
                    self._controller.focus_roblox()
                    screenshot = self._capture_screen.capture_jpeg()
                    decision = self._planner.plan(
                        screenshot,
                        goal=self._goal,
                        recent_events=list(self._events),
                        priority_command=self._active_user_instruction,
                    )
                except (RobloxWindowError, ControllerError) as error:
                    print(f"roblox window issue: {error}")
                    time.sleep(self._interval)
                    continue
                except APIStatusError as error:
                    print(f"openrouter error http {error.status_code}: {error}")
                    time.sleep(self._interval)
                    continue
                except Exception as error:
                    print(f"decision failed ({type(error).__name__}): {error}")
                    time.sleep(self._interval)
                    continue

                new_messages = [
                    message
                    for message in decision.visible_chat
                    if self._remember(message)
                ]

                print()
                print(f"step {step} | model: {decision.served_model}")
                if decision.scene_summary:
                    print(f"scene: {decision.scene_summary}")

                for message in new_messages:
                    print(f"chat from {message.username}: {message.text}")

                # Commands from allow-listed player accounts override autonomous
                # exploration. Simple controls are mapped locally; follow/free-form
                # gameplay goals stay active in the planner context.
                user_command = select_user_command(new_messages)
                action = decision.action

                if user_command is not None:
                    print(
                        f"user command from {user_command.username}: "
                        f"{user_command.text}"
                    )
                    if user_command.kind == "stop":
                        self._user_stopped = True
                        self._controller.emergency_stop()
                        self._active_user_instruction = (
                            "STOP. Remain stationary. Do not move, rotate, jump, "
                            "interact, or explore until a newer gameplay command arrives."
                        )
                    else:
                        self._user_stopped = False
                        if user_command.persistent:
                            self._active_user_instruction = (
                                f"{user_command.text} (from {user_command.username}); "
                                "treat this as the highest-priority gameplay goal until "
                                "a newer command replaces it"
                            )
                        else:
                            self._active_user_instruction = None

                    if user_command.action is not None:
                        action = user_command.action

                # A stop is sticky: ignore every model-selected action until
                # a newer recognized command explicitly resumes gameplay.
                if self._user_stopped:
                    action = PlannedAction(kind="wait", seconds=1.0)

                if self._user_stopped:
                    if decision.say is not None:
                        print("chat reply skipped because the player requested stop.")
                else:
                    try:
                        self._handle_reply(decision, new_messages)
                    except (RobloxWindowError, ControllerError) as error:
                        print(f"chat reply was not sent: {error}")

                try:
                    # An approval prompt temporarily focuses the terminal.
                    # Re-focus the verified Roblox Player before game input.
                    self._controller.focus_roblox()
                    result = self._execute_action(action)
                except (RobloxWindowError, ControllerError) as error:
                    result = f"action blocked: {error}"

                print(f"action: {result}")
                self._events.append(
                    f"step {step}: {result}; scene: {decision.scene_summary[:180]}"
                )
                time.sleep(self._interval)

        except KeyboardInterrupt:
            print("\nstopping autonomous play...")
        finally:
            self._controller.emergency_stop()
            print("all held inputs released. deepseek is stopped.")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="deepseek-roblox-play",
        description="Let the character observe and play Roblox with bounded actions.",
    )
    parser.add_argument(
        "--goal",
        default="Explore this area carefully, look around, and investigate visible objects that seem useful.",
        help="high-level gameplay goal for the character",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=1.5,
        help="seconds between decisions; minimum 1 (default: 1.5)",
    )
    parser.add_argument(
        "--steps",
        type=int,
        default=20,
        help="maximum number of decisions; use 0 for unlimited",
    )
    parser.add_argument(
        "--auto-chat",
        action="store_true",
        help="send short replies to newly visible allow-listed users without approval",
    )
    args = parser.parse_args()

    if args.steps < 0:
        parser.error("--steps cannot be negative")

    try:
        player = RobloxPlayerAgent(
            goal=args.goal,
            interval=args.interval,
            max_steps=args.steps,
            auto_chat=args.auto_chat,
        )
        player.run()
    except ConfigurationError as error:
        print(f"setup error: {error}")
    except (RobloxWindowError, ControllerError) as error:
        print(f"controller setup failed: {error}")


if __name__ == "__main__":
    main()
