"""Interactive terminal interface for the character brain."""

from __future__ import annotations

from openai import (
    APIConnectionError,
    APIStatusError,
    AuthenticationError,
    RateLimitError,
)

from .brain import ChatBrain
from .config import ConfigurationError, load_settings


def main() -> None:
    """Start a terminal chat session."""
    print("deepseekgotfluffed1 / phase 1")
    print("connecting the character prompt to openrouter...")

    try:
        settings = load_settings()
    except ConfigurationError as error:
        print(f"setup error: {error}")
        return

    brain = ChatBrain(settings)
    print(f"model: {settings.model}")
    print("ready. conversation history lasts for this session only.")
    print("commands: /reset, /help, /exit")

    while True:
        try:
            user_message = input("\nyou > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nclosing the chat.")
            break

        if not user_message:
            continue

        command = user_message.lower()
        if command in {"/exit", "/quit"}:
            print("deepseekgotfluffed1: ctrl+c would have worked too.")
            break

        if command == "/help":
            print("send a message to chat. /reset clears the conversation. /exit closes the app.")
            continue

        if command == "/reset":
            brain.reset()
            print("conversation reset.")
            continue

        try:
            answer = brain.reply(user_message)
        except AuthenticationError:
            print("openrouter rejected the api key. check OPENROUTER_API_KEY in .env.")
        except RateLimitError:
            print("openrouter rate limit or free-model quota reached. try again later.")
        except APIConnectionError:
            print("could not reach openrouter. check your internet connection.")
        except APIStatusError as error:
            print(
                f"openrouter returned http {error.status_code}. "
                "check model availability and your openrouter account limits."
            )
        except Exception as error:
            print(f"request failed ({type(error).__name__}): {error}")
        else:
            print(f"\ndeepseekgotfluffed1 > {answer}")


if __name__ == "__main__":
    main()
