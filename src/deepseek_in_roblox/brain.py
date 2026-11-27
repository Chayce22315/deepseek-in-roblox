"""OpenRouter-backed character brain."""

from __future__ import annotations

from openai import OpenAI

from .config import Settings


class ChatBrain:
    """A small chat-completion client with per-session conversation history."""

    _MAX_HISTORY_MESSAGES = 24

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = OpenAI(
            base_url=settings.base_url,
            api_key=settings.api_key,
            timeout=60.0,
            max_retries=2,
        )
        self._messages: list[dict[str, str]] = []
        self.reset()

    def reset(self) -> None:
        """Clear the conversation while keeping the character prompt."""
        self._messages = [
            {"role": "system", "content": self.settings.system_prompt}
        ]

    def reply(self, user_message: str) -> str:
        """Send one message and return the model's response."""
        message = user_message.strip()
        if not message:
            raise ValueError("message cannot be empty")

        self._messages.append({"role": "user", "content": message})

        try:
            response = self._client.chat.completions.create(
                model=self.settings.model,
                messages=self._messages,
                temperature=0.85,
                max_tokens=450,
            )
        except Exception:
            # Do not leave an unanswered user turn in the conversation.
            self._messages.pop()
            raise

        if not response.choices:
            self._messages.pop()
            raise RuntimeError("OpenRouter returned no response choices.")

        content = response.choices[0].message.content
        answer = content.strip() if isinstance(content, str) else ""

        if not answer:
            self._messages.pop()
            raise RuntimeError("The model returned an empty text response.")

        self._messages.append({"role": "assistant", "content": answer})
        self._trim_history()
        return answer

    def _trim_history(self) -> None:
        """Keep the system message and the most recent conversation turns."""
        while len(self._messages) > self._MAX_HISTORY_MESSAGES + 1:
            # Remove the oldest user/assistant pair, preserving the system prompt.
            del self._messages[1:3]
