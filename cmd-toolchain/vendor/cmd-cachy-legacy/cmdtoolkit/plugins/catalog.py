from __future__ import annotations

import json
import os
from pathlib import Path


SECTIONS = ("native", "extended", "security")


def module_roots(root: Path, config) -> list[Path]:
    """Search bundled modules, user modules, and optional external module roots."""
    candidates = [
        Path(root) / "config/modules",
        config.external_stage_path.parent / "modules",
    ]
    candidates.extend(
        Path(item).expanduser()
        for item in os.environ.get("CMD_CACHY_MODULE_PATHS", "").split(os.pathsep)
        if item
    )
    seen = set()
    result = []
    for candidate in candidates:
        path = candidate.resolve()
        if path in seen:
            continue
        seen.add(path)
        if path.is_dir():
            result.append(path)
    return result


def module_directories(root: Path, config) -> list[Path]:
    """A module directory may contain module.json and registered Stage classes."""
    result = []
    for base in module_roots(root, config):
        if (base / "module.json").is_file() or any(base.glob("*.py")):
            result.append(base)
        for child in sorted(base.iterdir()):
            if child.is_dir() and not child.name.startswith((".", "_")):
                if (child / "module.json").is_file() or any(child.glob("*.py")):
                    result.append(child)
    return result


def load_package_catalog(manifest_path: Path, root: Path, config) -> dict:
    """Merge built-in packages with extensions using the CLI and TUI alike."""
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    for name in SECTIONS:
        if not isinstance(manifest.get(name), list):
            raise ValueError(f"Package section must be a list: {name}")

    known = set()
    for section in SECTIONS:
        for entry in manifest[section]:
            candidates = entry.get("candidates") or [entry.get("image", entry.get("name"))]
            key = (section, str(candidates[0]).lower())
            known.add(key)

    for directory in module_directories(root, config):
        description = directory / "module.json"
        if not description.is_file():
            continue
        data = json.loads(description.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"Module manifest must be an object: {description}")
        packages = data.get("packages", {})
        if not isinstance(packages, dict):
            raise ValueError(f"Module packages must be an object: {description}")
        for section, entries in packages.items():
            if section not in SECTIONS:
                raise ValueError(f"Unsupported module package section: {section} ({description})")
            if not isinstance(entries, list):
                raise ValueError(f"Module package entries must be a list: {description}")
            for entry in entries:
                if not isinstance(entry, dict) or not entry.get("name"):
                    raise ValueError(f"Invalid package in module: {description}")
                candidates = entry.get("candidates") or [entry.get("image")]
                if not isinstance(candidates, list) or not candidates or not candidates[0]:
                    raise ValueError(f"Package needs candidates or image: {description}")
                key = (section, str(candidates[0]).lower())
                if key in known:
                    raise ValueError(f"Duplicate package {section}/{candidates[0]} in {description}")
                known.add(key)
                manifest[section].append(entry)
    return manifest
