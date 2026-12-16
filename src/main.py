"""Application entry point."""

from __future__ import annotations

from src.cli import WeatherAgentCLI


def main() -> None:
    cli = WeatherAgentCLI()
    cli.run()


if __name__ == "__main__":
    main()
