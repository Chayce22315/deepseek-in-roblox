"""Local configuration loading for the OpenRouter chat client."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

DEFAULT_MODEL = "openrouter/free"
DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
# This free variant was removed from the provider's free routing pool. Map
# existing local .env files to the official free-model router automatically.
LEGACY_DOLPHIN_FREE_MODEL = (
    "cognitivecomputations/dolphin-mistral-24b-venice-edition:free"
)


class ConfigurationError(RuntimeError):
    """Raised when required local configuration is missing or invalid."""


@dataclass(frozen=True)
class Settings:
    project_root: Path
    api_key: str = field(repr=False)
    model: str = DEFAULT_MODEL
    base_url: str = DEFAULT_BASE_URL
    system_prompt: str = field(default="", repr=False)


def find_project_root() -> Path:
    """Find the repository root without depending on the current subfolder."""
    current = Path.cwd().resolve()

    for candidate in (current, *current.parents):
        if (candidate / "pyproject.toml").is_file():
            return candidate

    # This is the expected location when the package is run from this checkout.
    return Path(__file__).resolve().parents[2]


def load_settings() -> Settings:
    """Load .env and the character prompt from the repository root."""
    root = find_project_root()
    load_dotenv(dotenv_path=root / ".env", override=False)

    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key or api_key.lower() in {
        "your_key_here",
        "your_actual_key",
        "put-your-openrouter-key-here",
        "replace_me",
    }:
        raise ConfigurationError(
            "OPENROUTER_API_KEY is missing. Add your private key to the .env "
            "file in the repository root."
        )

    model = os.getenv("OPENROUTER_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    if model == LEGACY_DOLPHIN_FREE_MODEL:
        model = DEFAULT_MODEL

    base_url = (
        os.getenv("OPENROUTER_BASE_URL", DEFAULT_BASE_URL).strip()
        or DEFAULT_BASE_URL
    ).rstrip("/")

    prompt_setting = os.getenv("SYSTEM_PROMPT_PATH", "prompts/system.txt").strip()
    prompt_path = Path(prompt_setting).expanduser()
    if not prompt_path.is_absolute():
        prompt_path = root / prompt_path

    try:
        system_prompt = prompt_path.read_text(encoding="utf-8").strip()
    except OSError as error:
        raise ConfigurationError(
            f"Could not read the system prompt at {prompt_path}: {error}"
        ) from error

    if not system_prompt:
        raise ConfigurationError(
            f"The system prompt is empty: {prompt_path}"
        )

    return Settings(
        project_root=root,
        api_key=api_key,
        model=model,
        base_url=base_url,
        system_prompt=system_prompt,
    )
