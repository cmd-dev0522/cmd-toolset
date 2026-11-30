"""Independent user configuration and package selection for CMD Toolset TUI.

Standard-library only. The older rice manager is intentionally never imported.
"""
import json
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

THEMES = ("graphite", "midnight", "amber", "forest", "violet", "crimson",
          "nord", "dracula", "catppuccin", "tokyo", "solarized", "ocean", "cyber", "rose")
PROFILES = ("desktop", "server", "custom")
DISPLAY_MODES = ("headless", "wayland", "x11")
DESKTOP_COMPONENTS = ("cosmic", "hyprland")
SERVER_COMPONENTS = ("sway", "labwc", "lxqt", "i3")
SECTIONS = ("Overview", "Native packages", "Applications", "Security",
            "Repositories", "Containers", "OS extension", "Themes", "Settings", "Help")
PACKAGES = {"Native packages": "native", "Applications": "extended", "Security": "security"}
PACKAGE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+_-]*$")
PREFIX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,23}$")
CONFIG_DIR = Path.home() / ".config" / "cmd-toolset"
CONFIG_FILE = CONFIG_DIR / "tui.json"

@dataclass(frozen=True)
class Package:
    name: str
    package: str
    category: str
    alternatives: tuple[str, ...] = ()
    description: str = ""

@dataclass
class Settings:
    prefix: str = "cmd"
    theme: str = "graphite"
    selected: list[str] = field(default_factory=list)
    display_alias: str = ""
    profile: str = "desktop"
    display_mode: str = "headless"
    desktop_components: list[str] = field(default_factory=list)
    server_components: list[str] = field(default_factory=list)
    stage_selections: dict[str, bool] = field(default_factory=dict)
    container_addons: list[str] = field(default_factory=list)
    container_engines: list[str] = field(default_factory=list)
    athena_roles: list[str] = field(default_factory=list)
    repo_setup_enabled: bool = False
    repo_sources: list[str] = field(default_factory=list)
    configure_flatpak: bool = False
    nix_scope: str = "single-user"
    service_features: list[str] = field(default_factory=list)
    summary_extras: list[str] = field(default_factory=list)
    kali_purple_tools: list[str] = field(default_factory=list)

def check_settings(obj):
    from .cyber_roles import check_roles
    check_roles(obj.athena_roles)
    from .kali_purple import validate_selection
    validate_selection(obj.kali_purple_tools)
    from .repository_setup import validate as validate_repository_setup
    validate_repository_setup(obj.repo_sources, obj.repo_setup_enabled,
                              obj.configure_flatpak, obj.nix_scope)
    if (not isinstance(obj.summary_extras, list) or len(obj.summary_extras) > 256
            or any(not isinstance(name, str) or
                   not re.fullmatch(r"[a-z][a-z0-9_-]{0,79}", name)
                   for name in obj.summary_extras)
            or len(set(obj.summary_extras)) != len(obj.summary_extras)):
        raise ValueError("Invalid planning-only summary extras")
    if (not isinstance(obj.service_features, list)
            or len(obj.service_features) > 2
            or any(name not in ("pixi", "mise") for name in obj.service_features)
            or len(set(obj.service_features)) != len(obj.service_features)):
        raise ValueError("Only distinct Pixi and mise service features are supported")
    if not PREFIX.fullmatch(obj.prefix):
        raise ValueError("Display prefix must contain 1–24 letters, digits, '_' or '-'")
    if obj.display_alias and not PREFIX.fullmatch(obj.display_alias):
        raise ValueError("Display alias must contain letters, digits, '_' or '-'")
    if obj.theme not in THEMES:
        raise ValueError("Unknown TUI theme")
    if obj.profile not in PROFILES:
        raise ValueError("Unknown installation profile")
    if obj.display_mode not in DISPLAY_MODES:
        raise ValueError("Unknown server display mode")
    if not isinstance(obj.desktop_components, list) or len(obj.desktop_components) > len(DESKTOP_COMPONENTS) or any(
        value not in DESKTOP_COMPONENTS for value in obj.desktop_components
    ):
        raise ValueError("Invalid desktop components")
    if not isinstance(obj.server_components, list) or len(obj.server_components) > len(SERVER_COMPONENTS) or any(
        value not in SERVER_COMPONENTS for value in obj.server_components
    ):
        raise ValueError("Invalid server components")
    from .container_selection import selected_engines
    selected_engines(obj.container_engines)
    if (not isinstance(obj.container_addons, list) or len(obj.container_addons) > 4
        or any(not isinstance(name, str) or name not in
               ("incus", "vmware", "distrobox", "dockhand")
               for name in obj.container_addons)):
        raise ValueError("Invalid independently selected container addons")
    if len(set(obj.container_addons)) != len(obj.container_addons):
        raise ValueError("Duplicate independently selected container addons")
    if not isinstance(obj.stage_selections, dict) or len(obj.stage_selections) > 64 or any(
        not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,49}", name)
        or name.startswith("hyprland_") or not isinstance(enabled, bool)
        for name, enabled in obj.stage_selections.items()
    ):
        raise ValueError("Invalid stage summary selections")
    if not isinstance(obj.selected, list) or len(obj.selected) > 128 or any(
        not isinstance(pkg, str) or not PACKAGE_NAME.fullmatch(pkg) for pkg in obj.selected
    ):
        raise ValueError("Invalid selected package name")
    return obj

def read_settings(path: Path = CONFIG_FILE):
    if path.is_symlink():
        raise ValueError("Refusing symlinked TUI settings")
    if not path.exists():
        return Settings()
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("Invalid TUI configuration schema")
    return check_settings(Settings(
        prefix=data.get("prefix", "cmd"),
        theme=data.get("theme", "graphite"),
        selected=list(data.get("selected", [])),
        display_alias=data.get("display_alias", ""),
        profile=data.get("profile", "desktop"),
        display_mode=data.get("display_mode", "headless"),
        desktop_components=data.get("desktop_components", []),
        server_components=data.get("server_components", []),
        stage_selections=data.get("stage_selections", {}),
        container_addons=data.get("container_addons", []),
        container_engines=data.get("container_engines", []),
        athena_roles=data.get("athena_roles", []),
        repo_setup_enabled=data.get("repo_setup_enabled", False),
        repo_sources=data.get("repo_sources",
                              ["nix"] if "nix" in data.get("selected", []) else []),
        configure_flatpak=data.get("configure_flatpak", False),
        nix_scope=data.get("nix_scope", "single-user"),
        service_features=data.get("service_features", []),
        summary_extras=data.get("summary_extras", []),
        kali_purple_tools=data.get("kali_purple_tools", []),
    ))

def save_settings(value: Settings, path: Path = CONFIG_FILE):
    value = check_settings(value)
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError("Refusing symlinked configuration path")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor, temp = tempfile.mkstemp(prefix=".tui-", dir=path.parent)
    try:
        import os
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as f:
            json.dump({"version": 1, "prefix": value.prefix,
                       "theme": value.theme, "selected": value.selected,
                       "display_alias": value.display_alias,
                       "profile": value.profile,
                       "display_mode": value.display_mode,
                       "desktop_components": value.desktop_components,
                       "server_components": value.server_components,
                       "stage_selections": value.stage_selections,
                       "container_addons": value.container_addons,
                       "container_engines": value.container_engines,
                       "athena_roles": value.athena_roles,
                       "repo_setup_enabled": value.repo_setup_enabled,
                       "repo_sources": value.repo_sources,
                       "configure_flatpak": value.configure_flatpak,
                       "nix_scope": value.nix_scope,
                       "service_features": value.service_features,
                       "summary_extras": value.summary_extras,
                       "kali_purple_tools": value.kali_purple_tools}, f, indent=2)
            f.write("\n")
        Path(temp).replace(path)
    finally:
        Path(temp).unlink(missing_ok=True)
    return path

def catalog_path(profile, workspace=None):
    if profile.variant != "cachyos":
        return None
    base = Path(workspace) if workspace else Path(__file__).resolve().parents[2]
    result = base / "cmd-toolchain-cachy/config/packages.json"
    if result.is_symlink():
        return None
    if not result.is_file():
        if workspace is not None:
            return None
        return Path(__file__).resolve().parent / "data/packages.json"
    return result

def load_catalog(profile, workspace=None):
    path = catalog_path(profile, workspace)
    if path is None:
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Invalid CachyOS package catalog")
    entries = []
    for section, key in PACKAGES.items():
        raw = data.get(key, [])
        if not isinstance(raw, list):
            continue
        for entry in raw:
            if not isinstance(entry, dict):
                continue
            variants = entry.get("candidates", [])
            if not isinstance(variants, list):
                continue
            candidates = [v for v in variants if isinstance(v, str) and PACKAGE_NAME.fullmatch(v)]
            if not candidates:
                continue
            name = entry.get("name") or candidates[0]
            if not isinstance(name, str):
                continue
            entries.append(Package(
                name=name.strip() or candidates[0],
                package=candidates[0],
                category=section,
                alternatives=tuple(candidates[1:]),
                description=str(entry.get("category", "package")),
            ))
    return entries

def selected_packages(settings):
    return list(dict.fromkeys(settings.selected))

def banner(settings, profile):
    return f"{settings.prefix.upper()} :: CMD Toolset / {profile.variant}"

def ui_summary(profile, settings, extension, catalog):
    return {
        "interface": "TUI", "command": "cmd-toolset",
        "headless_command": "cmd-toolset-cli",
        "os": profile.variant,
        "extension": extension.EXTENSION_ID if extension else None,
        "sections": list(SECTIONS), "theme": settings.theme,
        "display_prefix": settings.prefix,
        "catalog_entries": len(catalog),
        "selected_packages": selected_packages(settings),
        "rice_installer_enabled": False,
        "configuration_scope": "per-user",
        "profile": settings.profile,
        "display_mode": settings.display_mode,
        "desktop_components": settings.desktop_components,
        "server_components": settings.server_components,
        "stage_selections": settings.stage_selections,
        "container_addons": settings.container_addons,
        "athena_roles": settings.athena_roles,
        "repo_setup_enabled": settings.repo_setup_enabled,
        "repo_sources": settings.repo_sources,
        "configure_flatpak": settings.configure_flatpak,
        "nix_scope": settings.nix_scope,
        "service_features": settings.service_features,
        "summary_extras": settings.summary_extras,
        "kali_purple_tools": settings.kali_purple_tools,
    }
