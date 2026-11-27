"""deepseek in roblox project package."""


def main() -> None:
    """Run the interactive terminal chat."""
    from .cli import main as run_cli

    run_cli()
