"""Opt-in repository and package-manager setup preferences.

This module is planning-only: selecting repositories never imports signing
keys, downloads scripts, installs nix, modifies pacman.conf, or enables services.
"""
from __future__ import annotations
from pathlib import Path
import shutil

SOURCES = (
    ("chaotic_aur", "Chaotic AUR"),
    ("athena_blackarch", "Athena + BlackArch"),
    ("garuda", "Garuda"),
    ("paru", "Paru"),
    ("yay", "Yay"),
    ("flatpak", "Flatpak"),
    ("nix", "Nix"),
)
SOURCE_IDS = tuple(name for name, _ in SOURCES)
def sources_for(profile, extension=None):
    return tuple((key, label) for key, label in SOURCES
                 if key != "garuda" or (profile.variant == "cachyos"
                    and getattr(extension, "EXTENSION_ID", None) == "cachyos"))


NIX_SCOPES = ("single-user", "multi-user")
DOCS = {
    "chaotic_aur": "https://aur.chaotic.cx/",
    "athena_blackarch": "https://athenaos.org/en/configuration/repositories/",
    "garuda": "https://garudalinux.org/",
    "paru": "https://github.com/Morganamilo/paru",
    "yay": "https://github.com/Jguer/yay",
    "flatpak": "https://docs.flatpak.org/en/latest/using-flatpak.html",
    "nix": "https://nix.dev/manual/nix/latest/installation/",
}


def validate(selected, enabled=False, configure_flatpak=False, nix_scope="single-user"):
    if not isinstance(enabled, bool) or not isinstance(configure_flatpak, bool):
        raise ValueError("Repository toggles must be booleans")
    if not isinstance(selected, list) or len(selected) > len(SOURCE_IDS):
        raise ValueError("Invalid repository selection")
    if any(not isinstance(item, str) or item not in SOURCE_IDS for item in selected):
        raise ValueError("Unknown repository or package manager option")
    if len(set(selected)) != len(selected):
        raise ValueError("Duplicate repository or package manager option")
    if nix_scope not in NIX_SCOPES:
        raise ValueError("Nix scope must be single-user or multi-user")
    if configure_flatpak and "flatpak" not in selected:
        raise ValueError("Configure Flatpak requires Flatpak selection")
    return selected


def pacman_sections(path=Path("/etc/pacman.conf")):
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return ()
    return tuple(line.strip()[1:-1].lower() for line in lines
                 if line.strip().startswith("[") and line.strip().endswith("]")
                 and not line.lstrip().startswith("#"))


def plan(selected, *, enabled=False, configure_flatpak=False,
         nix_scope="single-user", which=shutil.which,
         pacman_config=Path("/etc/pacman.conf")):
    validate(selected, enabled, configure_flatpak, nix_scope)
    sections = pacman_sections(pacman_config)
    choices = []
    for source, label in SOURCES:
        if source not in selected:
            continue
        if source == "athena_blackarch":
            installed = "athena" in sections and "blackarch" in sections
        elif source == "chaotic_aur":
            installed = "chaotic-aur" in sections
        elif source == "garuda":
            installed = "garuda" in sections
        else:
            installed = which(source) is not None
        choices.append({
            "id": source, "name": label,
            "status": "available" if installed else "not installed/configured",
            "configured": installed,
            "setup": (
                "Review Athena + BlackArch keys, repository signatures and Arch compatibility"
                if source == "athena_blackarch"
                else "Review official signing keys and avoid replacing native Arch system packages"
                if source in {"chaotic_aur", "garuda"}
                else "Select Nix " + nix_scope + " installation; explicit installer required"
                if source == "nix"
                else "Use official provider installation instructions, explicitly confirm changes"
            ),
            "docs": DOCS[source],
        })
    return {
        "enabled": enabled,
        "choices": choices,
        "selected_count": len(selected),
        "flatpak_configuration": bool(enabled and configure_flatpak and "flatpak" in selected),
        "nix_installation_scope": nix_scope if "nix" in selected else None,
        "pacman_sections": sections,
        "applied": False,
        "plan_only": True,
        "note": "Ctrl+S saves a per-user plan only; no repository changes or installs.",
    }
