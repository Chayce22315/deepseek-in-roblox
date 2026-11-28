"""Interpret short gameplay commands from the two allow-listed chat users."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .vision.observer import TARGET_USER_PREFIXES, TargetChatMessage
from .vision.planner import PlannedAction


@dataclass(frozen=True)
class UserCommand:
    """A recognized instruction from an allow-listed Roblox chat user."""

    username: str
    text: str
    kind: str
    action: PlannedAction | None = None
    persistent: bool = False


def parse_user_command(message: TargetChatMessage) -> UserCommand | None:
    """Parse only clear gameplay commands from allow-listed usernames.

    Free-form instructions are passed to the visual planner as gameplay goals.
    Direct controls are mapped locally so they do not depend on another model
    interpretation once the screenshot has been read.
    """
    username = message.username.strip()
    normalized_user = username.lstrip("@").casefold()
    if not any(normalized_user.startswith(prefix) for prefix in TARGET_USER_PREFIXES):
        return None

    text = " ".join(message.text.casefold().split())
    text = text.strip(" .,!?:;")
    text = re.sub(r"^(?:(?:hey\s+)?(?:deepseekgotfluffed1|deepseek)[,:]?\s+)", "", text)
    text = re.sub(r"^(?:please|bro|bruh)\s+", "", text)
    if not text:
        return None

    if re.fullmatch(r"(?:stop|freeze|hold|stay|stay there|don't move|do not move|wait)", text):
        return UserCommand(
            username=username,
            text=message.text,
            kind="stop",
            action=PlannedAction(kind="wait", seconds=1.0),
            persistent=True,
        )

    if re.fullmatch(r"(?:jump|hop)", text):
        return UserCommand(
            username=username, text=message.text, kind="jump",
            action=PlannedAction(kind="jump"),
        )

    if re.fullmatch(r"(?:interact|press e|use)", text):
        return UserCommand(
            username=username, text=message.text, kind="interact",
            action=PlannedAction(kind="interact"),
        )

    move = re.fullmatch(
        r"(?:(?:move|go|walk|run)\s+)?"
        r"(forward|back|backward|left|right)"
        r"(?:\s+(?:for\s+)?(\d+(?:\.\d+)?)\s*(?:s|sec|secs|seconds)?)?",
        text,
    )
    if move:
        direction = move.group(1)
        direction = "backward" if direction in {"back", "backward"} else direction
        try:
            seconds = float(move.group(2)) if move.group(2) else 0.45
        except ValueError:
            seconds = 0.45
        seconds = min(0.8, max(0.1, seconds))
        return UserCommand(
            username=username,
            text=message.text,
            kind="move",
            action=PlannedAction(kind="move", direction=direction, seconds=seconds),
        )

    look = re.fullmatch(r"(?:look|turn)\s+(left|right|around)", text)
    if look:
        direction = look.group(1)
        dx = 120 if direction == "right" else -120 if direction == "left" else 120
        return UserCommand(
            username=username,
            text=message.text,
            kind="look",
            action=PlannedAction(kind="look", dx=dx, dy=0),
        )

    zoom = re.fullmatch(r"zoom(?:\s+(?:in|first person))?", text)
    if zoom:
        return UserCommand(
            username=username,
            text=message.text,
            kind="zoom",
            action=PlannedAction(kind="zoom", steps=12),
        )

    equip = re.fullmatch(r"(?:equip|select)\s+([1-3])", text)
    if equip:
        slot = int(equip.group(1))
        return UserCommand(
            username=username,
            text=message.text,
            kind="equip",
            action=PlannedAction(kind="equip", slot=slot),
        )

    if re.fullmatch(r"(?:follow me|come here|come with me|stay with me|keep up)", text):
        return UserCommand(
            username=username,
            text=message.text,
            kind="follow",
            persistent=True,
        )

    # Only imperative-style gameplay messages become persistent planner goals.
    if re.match(
        r"^(?:follow|come|head|go|move|walk|run|look|turn|explore|find|stay|"
        r"wait|stop|jump|interact|equip|zoom)\b",
        text,
    ):
        return UserCommand(
            username=username,
            text=message.text,
            kind="instruction",
            persistent=True,
        )

    return None
