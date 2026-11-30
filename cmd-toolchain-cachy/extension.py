"""CachyOS-specific CMD Toolset extension (no separate executable required)."""
import json
from pathlib import Path

EXTENSION_ID = "cachyos"
CATALOG = Path(__file__).resolve().parent / "config" / "packages.json"

def register(parser):
    parser.add_parser("garuda-plan", help="Preview curated Cachy-only Garuda candidates")

def _candidates():
    if not CATALOG.is_file():
        return []
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    if not isinstance(catalog, dict):
        raise ValueError("Invalid Cachy package catalog")
    return sorted({
        candidate
        for items in catalog.values() if isinstance(items, list)
        for item in items if isinstance(item, dict) and item.get("garuda_ok") is True
        for candidate in item.get("candidates", []) if isinstance(candidate, str)
    })

def run(args, profile):
    if profile.variant != EXTENSION_ID or args.action != "garuda-plan":
        raise ValueError("Not a CachyOS extension operation")
    return {
        "repository": "garuda", "mode": "plan-only",
        "activation": "requires explicit repository signing and compatibility review",
        "curated_packages": _candidates(),
    }

def doctor(profile):
    return {
        "extension": EXTENSION_ID,
        "package_catalog_present": CATALOG.is_file(),
        "garuda_candidates": len(_candidates()),
        "rice_installer_enabled": False,
    }
