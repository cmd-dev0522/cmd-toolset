#!/usr/bin/python3
from pathlib import Path

from cmdtoolkit.cli import ToolkitCLI


if __name__ == "__main__":
    raise SystemExit(ToolkitCLI(Path(__file__).resolve().parent).run())
