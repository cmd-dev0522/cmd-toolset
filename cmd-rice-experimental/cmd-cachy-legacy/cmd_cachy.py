#!/usr/bin/python3
from __future__ import annotations

import importlib
import os
import shutil
import subprocess
import sys
from pathlib import Path


TEXTUAL_PACKAGE = "python-textual"


def show_help():
    print("cmd-cachy launches the Textual configuration and installation TUI.")
    print("Use cmd-cachy-cli for scripts, automation, planning, validation, and direct installation.")
    print("Canonical commands always remain cmd-cachy and cmd-cachy-cli even when aliases are configured.")
    print("")
    print("Startup requirements:")
    print("  - sudo must be installed and the current user must have sudo privileges")
    print("  - Python Textual must be importable; cmd-cachy installs python-textual with pacman when missing")
    return 0


def ensure_sudo_privilege():
    """Verify that installation can elevate without running the TUI itself as root."""
    if os.geteuid() == 0:
        return True
    sudo = shutil.which("sudo")
    if not sudo:
        print("cmd-cachy requires sudo, but the sudo command was not found.", file=sys.stderr)
        return False
    print("Checking sudo privileges...")
    result = subprocess.run([sudo, "-v"], check=False)
    if result.returncode != 0:
        print("cmd-cachy requires sudo privileges to install packages and configure the system.", file=sys.stderr)
        return False
    return True


def textual_available():
    try:
        importlib.import_module("textual")
        return True
    except ModuleNotFoundError:
        return False


def ensure_textual():
    """Use the distro package for Textual so cmd-cachy does not modify Python with pip."""
    if textual_available():
        return True
    pacman = shutil.which("pacman")
    if not pacman:
        print(
            f"Textual is missing and pacman was not found. Install {TEXTUAL_PACKAGE} before running cmd-cachy.",
            file=sys.stderr,
        )
        return False
    print(f"Python Textual is missing. Installing required package: {TEXTUAL_PACKAGE}")
    command = [pacman, "-S", "--needed", "--noconfirm", TEXTUAL_PACKAGE]
    if os.geteuid() != 0:
        sudo = shutil.which("sudo")
        if not sudo:
            return False
        command = [sudo, *command]
    if subprocess.call(command) != 0:
        print(f"Failed to install {TEXTUAL_PACKAGE}.", file=sys.stderr)
        return False
    importlib.invalidate_caches()
    if textual_available():
        return True
    print(
        f"{TEXTUAL_PACKAGE} was installed, but Textual is not importable by {sys.executable}. "
        "Run cmd-cachy with the system Python (/usr/bin/python3).",
        file=sys.stderr,
    )
    return False


def check_requirements():
    # Browsing profiles and switching existing configs does not need sudo.
    if not ensure_textual():
        return False
    return True


def main():
    if any(argument in {"-h", "--help"} for argument in sys.argv[1:]):
        return show_help()
    if sys.argv[1:]:
        print("cmd-cachy is the interactive TUI. Use cmd-cachy-cli for command-line arguments.", file=sys.stderr)
        return 2
    if not check_requirements():
        return 2
    from cmdtoolkit.tui import CmdCachyApp

    root = Path(__file__).resolve().parent
    result = CmdCachyApp(root).run()
    while result and result.get("action") == "reload":
        result = CmdCachyApp(root).run()
    if not result:
        return 0
    if result.get("action") == "rice":
        operation = result["rice_action"]
        command = [
            sys.executable, str(root / "cmd_cachy_cli.py"),
            "--config", result["config"], "rice", operation,
        ]
        if operation in ("switch", "uninstall", "import", "install", "deps-install", "dependencies", "setup") and result.get("rice_target"):
            command.extend(["--to", result["rice_target"]])
        if operation in ("switch", "uninstall", "rollback", "import", "install", "deps-install", "build", "setup"):
            command.append("--confirm")
        # Rice profiles are per-user: never sudo these operations.
        return subprocess.call(command)
    if result.get("action") != "install":
        return 0
    command = [sys.executable, str(root / "cmd_cachy_cli.py"), "--config", result["config"], "install"]
    if os.geteuid() != 0:
        command = ["sudo", *command]
    return subprocess.call(command)


if __name__ == "__main__":
    raise SystemExit(main())
