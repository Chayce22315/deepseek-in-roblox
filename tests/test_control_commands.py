"""Tests for high-priority Roblox gameplay chat commands."""

from __future__ import annotations

import unittest

from deepseek_in_roblox.control_commands import parse_user_command, select_user_command
from deepseek_in_roblox.vision.observer import TargetChatMessage


class CommandParserTests(unittest.TestCase):
    def parse(self, text: str, username: str = "myrival"):

        return parse_user_command(TargetChatMessage(username=username, text=text))

    def test_emphatic_stop_phrases(self) -> None:
        for text in ("STOP", "STOP THAT", "I SAID STOP", "SAID STOP", "stop moving", "please stop"):
            with self.subTest(text=text):
                command = self.parse(text)
                self.assertIsNotNone(command)
                self.assertEqual(command.kind, "stop")

    def test_stop_handles_member_display_prefix(self) -> None:
        command = self.parse("STOP THAT", username="[Member] myrival")
        self.assertIsNotNone(command)
        self.assertEqual(command.kind, "stop")

    def test_stop_takes_priority_over_later_chatter(self) -> None:
        command = select_user_command([
            TargetChatMessage(username="myrival", text="STOP THAT"),
            TargetChatMessage(username="myrival", text="hahaha"),
            TargetChatMessage(username="iamtimmyinaalt", text="yo"),
        ])
        self.assertIsNotNone(command)
        self.assertEqual(command.kind, "stop")

    def test_direct_movement_command(self) -> None:
        command = self.parse("forward 0.7s")
        self.assertIsNotNone(command)
        self.assertEqual(command.kind, "move")
        self.assertEqual(command.action.direction, "forward")
        self.assertEqual(command.action.seconds, 0.7)

    def test_follow_is_persistent(self) -> None:
        command = self.parse("follow me")
        self.assertIsNotNone(command)
        self.assertEqual(command.kind, "follow")
        self.assertTrue(command.persistent)

    def test_untrusted_sender_is_ignored(self) -> None:
        command = self.parse("STOP THAT", username="random_player")
        self.assertIsNone(command)


if __name__ == "__main__":
    unittest.main()
