"""Allow `python -m wavescrub` as an alias for the `wavescrub` command."""

from .cli import entry

if __name__ == "__main__":
    entry()
