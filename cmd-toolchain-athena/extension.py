"""Athena Core/WSL-specific CMD Toolset extension (no extra CLI required)."""
import platform
from pathlib import Path

EXTENSION_ID = "athena"

def _status():
    try:
        is_wsl = "microsoft" in Path("/proc/version").read_text(errors="replace").lower()
    except OSError:
        is_wsl = False
    return {
        "wsl": is_wsl,
        "docker_container": Path("/.dockerenv").exists(),
        "architecture": platform.machine(),
        "headless": True,
        "rice_installer_enabled": False,
    }

def register(parser):
    parser.add_parser("wsl-info", help="Inspect Athena WSL/container environment")

def run(args, profile):
    if profile.variant != EXTENSION_ID or args.action != "wsl-info":
        raise ValueError("Not an Athena extension operation")
    return _status()

def doctor(profile):
    return {"extension": EXTENSION_ID, **_status()}
