"""OpenRouter-backed character brain with streaming responses."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from openai import OpenAI

from .config import Settings


def _text_from_content(content: Any) -> str:
    """Normalize text returned as either a string or content-part list."""
    if isinstance(content, str):
        return content

    if isinstance(content, list):
        pieces: list[str] = []
        for part in content:
            if isinstance(part, dict):
                value = part.get("text")
            else:
                value = getattr(part, "text", None)

            if isinstance(value, str):
                pieces.append(value)
        return "".join(pieces)

    return ""


class ChatBrain:
    """A chat-completion client with per-session conversation history."""

    _MAX_HISTORY_MESSAGES = 24

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = OpenAI(
            base_url=settings.base_url,
            api_key=settings.api_key,
            timeout=180.0,
            max_retries=2,
        )
        self._messages: list[dict[str, str]] = []
        self.reset()

    def reset(self) -> None:
        """Clear the conversation while keeping the character prompt."""
        self._messages = [
            {"role": "system", "content": self.settings.system_prompt}
        ]

    def reply(
        self,
        user_message: str,
        on_token: Callable[[str], None] | None = None,
    ) -> str:
        """Send one message, stream its visible text, and return the full reply."""
        message = user_message.strip()
        if not message:
            raise ValueError("message cannot be empty")

        self._messages.append({"role": "user", "content": message})

        answer_parts: list[str] = []
        actual_model = self.settings.model
        actual_provider = "not reported"
        finish_reason = "not reported"
        usage: Any = None

        try:
            stream = self._client.chat.completions.create(
                model=self.settings.model,
                messages=self._messages,
                temperature=0.85,
                # Leave room for a useful answer. The free router can select
                # reasoning models that otherwise spend a tiny output budget
                # entirely on reasoning and return no visible text.
                max_tokens=1200,
                # Ask compatible reasoning models to keep reasoning lightweight
                # and omit reasoning tokens from the user-facing response.
                extra_body={
                    "reasoning": {
                        "effort": "low",
                        "exclude": True,
                    }
                },
                stream=True,
                stream_options={"include_usage": True},
            )

            for chunk in stream:
                chunk_model = getattr(chunk, "model", None)
                if isinstance(chunk_model, str) and chunk_model:
                    actual_model = chunk_model

                chunk_provider = getattr(chunk, "provider", None)
                if isinstance(chunk_provider, str) and chunk_provider:
                    actual_provider = chunk_provider

                if getattr(chunk, "usage", None) is not None:
                    usage = chunk.usage

                if not chunk.choices:
                    continue

                choice = chunk.choices[0]
                if choice.finish_reason:
                    finish_reason = choice.finish_reason

                fragment = _text_from_content(
                    getattr(choice.delta, "content", None)
                )
                if fragment:
                    answer_parts.append(fragment)
                    if on_token is not None:
                        on_token(fragment)

        except Exception:
            # Do not leave an unanswered user turn in the conversation.
            self._messages.pop()
            raise

        answer = "".join(answer_parts).strip()
        if not answer:
            self._messages.pop()

            completion_tokens = getattr(usage, "completion_tokens", None)
            completion_details = getattr(
                usage, "completion_tokens_details", None
            )
            reasoning_tokens = getattr(
                completion_details, "reasoning_tokens", None
            )

            details = [
                "OpenRouter finished without returning visible text.",
                f"served model: {actual_model}",
                f"provider: {actual_provider}",
                f"finish_reason: {finish_reason}",
            ]
            if completion_tokens is not None:
                details.append(f"completion tokens: {completion_tokens}")
            if reasoning_tokens is not None:
                details.append(f"reasoning tokens: {reasoning_tokens}")
            if finish_reason == "length":
                details.append(
                    "the model likely used its output-token budget before "
                    "producing a visible answer; try again or use a different "
                    "free model."
                )
            else:
                details.append(
                    "the selected free provider may be warming up or may have "
                    "returned an empty completion. try once more."
                )

            raise RuntimeError(" ".join(details))

        self._messages.append({"role": "assistant", "content": answer})
        self._trim_history()
        return answer

    def _trim_history(self) -> None:
        """Keep the system message and the most recent conversation turns."""
        while len(self._messages) > self._MAX_HISTORY_MESSAGES + 1:
            # Remove the oldest user/assistant pair, preserving the system prompt.
            del self._messages[1:3]
