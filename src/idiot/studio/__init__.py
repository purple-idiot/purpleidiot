"""Local browser-based Purple Idiot Studio.

Install the optional UI dependencies with `pip install purple-idiot[studio]`,
then run `purple-idiot-studio`.
"""


def main():
    """Launch the local Studio web application."""
    from .server import main as _main

    return _main()


__all__ = ["main"]
