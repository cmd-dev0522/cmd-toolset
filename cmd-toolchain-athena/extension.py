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
    parser.add_parser("control-status", help="Inspect Athena configuration and system-control readiness")

def run(args, profile):
    if profile.variant != EXTENSION_ID or args.action not in ("wsl-info", "control-status"):
        raise ValueError("Not an Athena extension operation")
    if args.action == "control-status":
        from cmd_toolchain.container_engines import read_config, mode_status
        from cmd_toolchain.tui_model import read_settings
        config = read_config()
        settings = read_settings()
        return {**_status(), "scope": "Athena configuration and control",
                "engine_mode": config["mode"], "engine_status": mode_status(config["mode"]),
                "repository_preferences": settings.repo_sources,
                "configuration_scope": "per-user", "executed": False}
    return _status()

def doctor(profile):
    return {"extension": EXTENSION_ID, **_status()}
