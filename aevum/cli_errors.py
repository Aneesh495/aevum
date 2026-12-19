"""Report expected command-line failures without a traceback."""

from collections.abc import Callable
import sys


def run_cli(action: Callable[[], None]) -> None:
    try:
        action()
    except (OSError, ValueError) as exc:
        print(f"aevum: {exc}", file=sys.stderr)
        raise SystemExit(1) from None
    except Exception as exc:
        if type(exc).__module__.startswith("duckdb"):
            print(f"aevum: {exc}", file=sys.stderr)
            raise SystemExit(1) from None
        raise
