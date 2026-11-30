"""Single catalog and numbered-stage registry for CMD Toolset.

The legacy stage numbers are stable. Future packages added through declarative
JSON extension files retain a curated command group, a subcategory and a stage.
No arbitrary Python code from catalog extensions is executed.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import json
import re

GROUPS = (
    ("cli", "CLI / TUI"),
    ("development", "development"),
    ("system", "system tools"),
    ("apps", "desktop apps"),
    ("media", "media / office"),
    ("games", "Games"),
    ("server", "Server tools"),
)
CATEGORIES = tuple(name for name, _ in GROUPS) + ("security",)
STAGE_GROUPS = (
    ("Repositories", ("repositories", "flathub")),
    ("Packages", ("native_packages", "extended_apps", "security_packages", "nerd_fonts")),
    ("Desktop", ("cosmic", "hyprland", "sway", "labwc", "lxqt", "i3")),
    ("Containers / VMs", ("containers", "incus", "distrobox", "dockhand", "vmware")),
    ("Services", ("surrealdb", "herdr", "omniget", "integrations", "services", "post_validate", "post_verify")),
)
STAGE_IDS = tuple(s for _, names in STAGE_GROUPS for s in names)
DEFAULT_STAGE = {"native": "native_packages", "extended": "extended_apps",
                 "security": "security_packages"}
_VALID = re.compile(r"^[a-z][a-z0-9_]{0,49}$")
_PACKAGE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+_-]*$")
MEDIA = {"office", "media", "media_cli", "graphics"}
SYSTEM = {"base", "system", "mirror", "shell", "uncategorized"}
DEVELOPMENT = {"tooling", "editor", "git", "processing", "request", "devapp"}


@dataclass(frozen=True)
class CatalogRecord:
    package: str
    name: str
    group: str
    category: str
    stage: str
    stage_number: int
    source: str
    selectable: bool = True


def plan_extra_key(kind, value):
    """Stable, safe settings ID for non-pacman stage tools."""
    slug = re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")[:55]
    if not slug:
        raise ValueError("A plan-only catalog item needs a nonempty ID")
    result = kind + "-" + slug
    if not re.fullmatch(r"[a-z][a-z0-9_-]{0,79}", result):
        raise ValueError("Invalid plan-only tool identifier")
    return result


def stage_number(stage, additional=None):
    if stage in STAGE_IDS:
        return STAGE_IDS.index(stage) + 1
    if isinstance(additional, dict) and stage in additional:
        number = additional[stage]
        if type(number) is int and number >= 25:
            return number
    raise ValueError("Extension stages require an explicit stable stage_number >= 25: " + str(stage))


def choose_group(section, entry):
    explicit = entry.get("tui_section")
    if explicit in CATEGORIES:
        return explicit
    category = entry.get("category", "uncategorized")
    if section == "security":
        return "security"
    if category in MEDIA:
        return "media"
    if category in SYSTEM:
        return "system"
    if category in DEVELOPMENT:
        return "development"
    if section == "extended" or category in {"app", "browser", "appimage", "universal", "virtualization"}:
        return "apps"
    return "cli"


def load_catalog_extensions(path: Path):
    """Read only .json extension entries with mandatory categorization."""
    root = Path(path)
    if not root.exists():
        return ()
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Catalog extensions require a real directory")
    packages = []
    for file in sorted(root.glob("*.json")):
        if file.is_symlink() or file.stat().st_size > 128 * 1024:
            raise ValueError("Invalid extension file: " + file.name)
        data = json.loads(file.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("packages"), list):
            raise ValueError("Extension needs a packages array: " + file.name)
        for item in data["packages"]:
            if not isinstance(item, dict):
                raise ValueError("Invalid extension entry")
            name, group = item.get("name"), item.get("tui_section")
            category, stage = item.get("category"), item.get("stage")
            ids = item.get("candidates")
            if (not isinstance(name, str) or not name.strip()
                or group not in CATEGORIES or not isinstance(category, str)
                or not _VALID.fullmatch(category) or not isinstance(stage, str)
                or not _VALID.fullmatch(stage) or not isinstance(ids, list)
                or len(ids) != 1 or not isinstance(ids[0], str)
                or not _PACKAGE.fullmatch(ids[0])):
                raise ValueError("Invalid curated extension item: " + str(item))
            number = item.get("stage_number")
            if stage in STAGE_IDS:
                if number is not None and number != stage_number(stage):
                    raise ValueError("Builtin stage number may not change: " + stage)
            elif type(number) is not int or not 25 <= number <= 9999:
                raise ValueError("New stage requires explicit stage_number 25..9999: " + stage)
            server_category = item.get("server_category")
            if server_category is not None and (
                    not isinstance(server_category, str) or not _VALID.fullmatch(server_category)):
                raise ValueError("Invalid server_category")
            packages.append(("native", {
                "name": name.strip(), "candidates": ids, "verify": [],
                "category": category, "tui_section": group, "stage": stage,
                **({"stage_number": number} if number is not None else {}),
                **({"server_category": server_category} if server_category else {}),
            }))
    return tuple(packages)


def extend_groups(groups, path):
    known = {entry["candidates"][0]: entry
             for cats in groups.values() for entries in cats.values()
             for _, entry in entries if entry.get("candidates")}
    for section, item in load_catalog_extensions(path):
        pkg = item["candidates"][0]
        target = item["tui_section"]
        if pkg in known:
            # Only the server group can mirror an already-curated native item.
            if target != "server":
                raise ValueError("Duplicate extension package: " + pkg)
            known[pkg]["server_category"] = item.get("server_category") or "server"
            known[pkg]["curated_group"] = "server"
            known[pkg]["stage"] = item["stage"]
            if "stage_number" in item:
                known[pkg]["stage_number"] = item["stage_number"]
            continue
        known[pkg] = item
        if target == "server":
            # Legacy tab-server is a mirror; original installer catalog only
            # enumerates six canonical package groups, not a seventh one.
            item["server_category"] = item.get("server_category") or "server"
            item["curated_group"] = "server"
            target = "system"
        groups[target][item["category"]].append((section, item))
    return groups


def build_groups(catalog, extension_dir=None):
    groups = {name: defaultdict(list) for name in
              ("cli", "development", "system", "apps", "media", "games", "security")}
    for section in ("native", "extended", "security"):
        for entry in catalog.get(section, ()):
            # Nix installation scope is managed in the Repositories category.
            if (entry.get("candidates") or [None])[0] == "nix":
                continue
            group = choose_group(section, entry)
            if group == "server":
                entry["server_category"] = entry.get("server_category") or "server"
                entry["curated_group"] = "server"
                group = "system"
            groups[group][entry.get("category") or "uncategorized"].append((section, entry))
    # Preserve Mise in CLI/TUI > manager (legacy layout), not development.
    for cats in groups.values():
        for category, entries in list(cats.items()):
            for section, entry in list(entries):
                if (entry.get("candidates") or [None])[0] == "mise":
                    entries.remove((section, entry))
                    groups["cli"]["manager"].append((section, entry))
            if not entries:
                del cats[category]
    if extension_dir is not None:
        extend_groups(groups, extension_dir)
    return groups


def records_from_groups(groups):
    candidates = []
    seen = set()
    extensions = {}
    for group, cats in groups.items():
        for category, entries in cats.items():
            for section, entry in entries:
                ids = entry.get("candidates") or []
                if not ids:
                    continue
                package = ids[0]
                stage = entry.get("stage") or DEFAULT_STAGE.get(section, "native_packages")
                if not isinstance(stage, str) or not _VALID.fullmatch(stage):
                    raise ValueError("Invalid stage for " + str(package))
                if package in seen:
                    raise ValueError("Duplicate package: " + package)
                seen.add(package)
                supplied = entry.get("stage_number")
                if stage in STAGE_IDS:
                    if supplied is not None and supplied != stage_number(stage):
                        raise ValueError("Builtin stage number cannot change: " + stage)
                else:
                    if type(supplied) is not int or not 25 <= supplied <= 9999:
                        raise ValueError("Explicit stage_number required for " + stage)
                    if stage in extensions and extensions[stage] != supplied:
                        raise ValueError("Conflicting stage number for " + stage)
                    extensions[stage] = supplied
                candidates.append((package, str(entry["name"]),
                                   str(entry.get("curated_group") or group),
                                   str(category), stage, section))
    if len(set(extensions.values())) != len(extensions):
        raise ValueError("Different extension stages cannot share a number")
    return tuple(sorted(
        (CatalogRecord(p, n, g, c, s, stage_number(s, extensions), origin)
         for p, n, g, c, s, origin in candidates),
        key=lambda x: (x.stage_number, x.group, x.category, x.name.casefold())
    ))


def stage_inventory(records):
    groups = defaultdict(list)
    for item in records:
        groups[item.stage].append(item)
    return dict(groups)


def server_mirror_records(groups):
    """All server-capable tools, not merely the eight server-only additions.

    Reuses canonical package IDs so the TUI and CLI share one selection.
    Multiple server categories never duplicate an install candidate.
    """
    from dataclasses import replace
    canonicals = {row.package: row for row in records_from_groups(groups)}
    server = []
    seen = set()
    for categories in groups.values():
        for entries in categories.values():
            for _section, entry in entries:
                target = (entry.get("candidates") or [None])[0]
                if (not target or target in seen
                        or not entry.get("server_category")):
                    continue
                seen.add(target)
                original = canonicals[target]
                server.append(replace(
                    original, group="server",
                    category=str(entry["server_category"])
                ))
    return tuple(sorted(server, key=lambda item: (
        item.stage_number, item.category, item.name.casefold()
    )))


def _catalog_groups(workspace):
    root = Path(workspace)
    data = Path(__file__).resolve().parent / "data"
    return build_groups(json.loads((data / "packages.json").read_text(encoding="utf-8")),
                        data / "catalog_extensions")


def load_server_records(workspace):
    return server_mirror_records(_catalog_groups(workspace))


def load_records(workspace):
    return records_from_groups(_catalog_groups(workspace))
