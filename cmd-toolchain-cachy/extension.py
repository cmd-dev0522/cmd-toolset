"""CachyOS-specific CMD Toolset extension (no separate executable required)."""
import json
import subprocess
from pathlib import Path

EXTENSION_ID = "cachyos"
CATALOG = Path(__file__).resolve().parents[1] / "cmd-toolchain" / "cmd_toolchain" / "data" / "packages.json"

def register(parser):
    parser.add_parser("garuda-plan", help="Preview curated Cachy-only Garuda candidates")

def _candidates():
    # Only gaming/application compatibility candidates, never system replacements.
    file = Path(__file__).resolve().parent / "config/garuda-gaming.json"
    return sorted(json.loads(file.read_text(encoding="utf-8"))["packages"])

def _available():
    try:
        result = subprocess.run(["pacman", "-Sl", "garuda"], check=False,
                                text=True, capture_output=True, timeout=8)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode:
        return None
    return {line.split()[1] for line in result.stdout.splitlines()
            if len(line.split()) >= 3 and line.split()[0] == "garuda"}

def run(args, profile):
    if profile.variant != EXTENSION_ID or args.action != "garuda-plan":
        raise ValueError("Not a CachyOS extension operation")
    available = _available()
    return {
        "repository": "garuda", "mode": "plan-only",
        "activation": "requires explicit repository signing and compatibility review",
        "curated_packages": _candidates(),
        "available_gaming_packages": sorted(set(_candidates()) & available) if available is not None else None,
        "policy": "Gaming catalog only; Sync/Search, no default installation or upgrades.",
    }

def doctor(profile):
    return {
        "extension": EXTENSION_ID,
        "package_catalog_present": CATALOG.is_file(),
        "garuda_candidates": len(_candidates()),
        "rice_installer_enabled": False,
    }
