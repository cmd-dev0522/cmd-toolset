from __future__ import annotations

import base64
import binascii
import os
import re
from dataclasses import dataclass, field
from pathlib import Path


class SimpleYaml:
    @classmethod
    def parse_scalar(cls, value: str):
        value = value.strip()
        if value in {"true", "false"}:
            return value == "true"
        if value == "[]":
            return []
        if value == "{}":
            return {}
        if value in {"null", "~"}:
            return None
        if value.startswith("[") and value.endswith("]"):
            body = value[1:-1].strip()
            if not body:
                return []
            return [part.strip().strip("\"") for part in body.split(",") if part.strip()]
        if value.startswith("\"") and value.endswith("\""):
            return value[1:-1]
        try:
            return int(value)
        except ValueError:
            return value

    @classmethod
    def load(cls, text: str):
        result = {}
        section = None
        for line_number, raw in enumerate(text.splitlines(), 1):
            line = raw.strip("\n")
            if not line.strip():
                continue
            if line.lstrip().startswith("#"):
                continue
            if not line.startswith((" ", "\t")):
                if ":" not in line:
                    raise ValueError(f"Invalid YAML line {line_number}: {raw}")
                key, value = [part.strip() for part in line.split(":", 1)]
                if value:
                    result[key] = cls.parse_scalar(value)
                    section = None
                else:
                    result[key] = {}
                    section = key
                continue
            if section is None:
                raise ValueError(f"Unexpected indentation on YAML line {line_number}: {raw}")
            stripped = line.strip()
            if ":" not in stripped:
                raise ValueError(f"Invalid YAML line {line_number}: {raw}")
            key, value = [part.strip() for part in stripped.split(":", 1)]
            result[section][key] = cls.parse_scalar(value)
        return result


@dataclass
class ToolkitConfig:
    path: Path
    version: int
    command_prefix: str
    command_phrase: str
    profile: str
    display_mode: str
    desktop_components: list[str]
    server_wayland_components: list[str]
    server_x11_components: list[str]
    external_stage_path: Path
    motd_user_override: Path
    stages: dict[str, bool]
    container_mode: str
    features: dict[str, bool]
    server_categories: dict[str, bool]
    package_selections: dict[str, bool] = field(default_factory=dict)
    custom_rice_commands: str = ""

    SERVER_CATEGORY_DEFAULTS = {
        "development": True,
        "media": True,
        "office_cli": True,
        "security": True,
        "containers": True,
    }

    FEATURE_DEFAULTS = {
        "athena": True,
        "chaotic_aur": True,
        "garuda": True,
        "paru": True,
        "yay": True,
        "flatpak": True,
        "nix": True,
        "pixi": True,
        "mise": True,
    }

    @classmethod
    def load(
        cls,
        root: Path,
        path: str | Path | None = None,
        prefix: str | None = None,
        user_home: Path | None = None,
        container_mode: str | None = None,
        command_phrase: str | None = None,
        profile: str | None = None,
        display_mode: str | None = None,
        desktop_components=None,
        server_wayland_components=None,
        server_x11_components=None,
        feature_overrides: dict[str, bool | None] | None = None,
        server_category_overrides: dict[str, bool | None] | None = None,
    ):
        home = user_home or Path.home()
        requested = cls.expand_path(path, home) if path else cls.default_path(root)
        if not requested.is_absolute():
            requested = (Path.cwd() / requested).resolve()
        if not requested.exists():
            raise FileNotFoundError(f"Toolkit config not found: {requested}")
        text = requested.read_text()
        try:
            import yaml
        except ImportError:
            data = SimpleYaml.load(text)
        else:
            data = yaml.safe_load(text) or {}
        if not isinstance(data, dict):
            raise ValueError(f"Toolkit YAML root must be a mapping: {requested}")
        raw_stages = data.get("stages")
        if raw_stages is None:
            raw_stages = {}
        if not isinstance(raw_stages, dict):
            raise ValueError(f"Toolkit YAML stages must be a mapping: {requested}")
        stages = {}
        for name, value in raw_stages.items():
            if isinstance(value, dict):
                value = value.get("enabled", True)
            if not isinstance(value, bool):
                raise ValueError(f"Stage {name} must be true or false")
            stages[str(name)] = value
        raw_prefix = (
            prefix if prefix is not None
            else os.environ.get("CMD_CACHY_PREFIX") or str(
                data.get("prefix", data.get("command_prefix", "cmd"))
            )
        )
        configured_prefix = cls.normalize_prefix(raw_prefix)
        phrase_source = command_phrase if command_phrase is not None else os.environ.get("CMD_CACHY_COMMAND_PHRASE", data.get("command_phrase", ""))
        configured_phrase = cls.normalize_command_phrase(phrase_source)
        configured_container_mode = cls.normalize_container_mode(
            container_mode or os.environ.get("CMD_CACHY_CONTAINER_MODE") or str(data.get("container_mode", "docker+podman"))
        )
        configured_profile = cls.normalize_profile(profile or os.environ.get("CMD_CACHY_PROFILE") or str(data.get("profile", "desktop")))
        configured_display = cls.normalize_display_mode(display_mode or os.environ.get("CMD_CACHY_DISPLAY_MODE") or str(data.get("display_mode", "headless")))
        desktops = cls.normalize_components(
            desktop_components if desktop_components is not None else data.get("desktop_components", ["cosmic", "hyprland"]),
            {"cosmic", "hyprland"},
            "desktop components",
        )
        wayland = cls.normalize_components(
            server_wayland_components if server_wayland_components is not None else data.get("server_wayland_components", ["sway", "labwc"]),
            {"sway", "labwc"},
            "server Wayland components",
        )
        x11 = cls.normalize_components(
            server_x11_components if server_x11_components is not None else data.get("server_x11_components", ["lxqt", "i3"]),
            {"lxqt", "i3"},
            "server X11 components",
        )
        raw_features = data.get("features")
        if raw_features is None:
            raw_features = {}
        if not isinstance(raw_features, dict):
            raise ValueError(f"Toolkit YAML features must be a mapping: {requested}")
        features = dict(cls.FEATURE_DEFAULTS)
        for name, value in raw_features.items():
            if name not in features:
                raise ValueError(f"Unknown feature option: {name}")
            if not isinstance(value, bool):
                raise ValueError(f"Feature {name} must be true or false")
            features[name] = value
        for name, value in (feature_overrides or {}).items():
            if value is None:
                continue
            if name not in features:
                raise ValueError(f"Unknown feature option: {name}")
            features[name] = bool(value)
        if features["garuda"]:
            features["chaotic_aur"] = True
        encoded_rice = data.get("custom_rice_commands_b64", "")
        if not isinstance(encoded_rice, str):
            raise ValueError("Custom rice script must be a base64-encoded string")
        try:
            commands = base64.b64decode(encoded_rice, validate=True).decode("utf-8")
        except (ValueError, UnicodeError, binascii.Error) as error:
            raise ValueError("Invalid custom rice commands encoding") from error
        if len(commands.encode("utf-8")) > 32768:
            raise ValueError("Custom rice script exceeds 32 KiB")
        raw_packages = data.get("package_selections")
        if raw_packages is None:
            raw_packages = {}
        if not isinstance(raw_packages, dict):
            raise ValueError("package_selections must be a mapping")
        for name, enabled in raw_packages.items():
            if not isinstance(name, str) or not isinstance(enabled, bool):
                raise ValueError("Package selections must map names to booleans")
        raw_server_categories = data.get("server_categories")
        if raw_server_categories is None:
            raw_server_categories = {}
        if not isinstance(raw_server_categories, dict):
            raise ValueError(f"Toolkit YAML server_categories must be a mapping: {requested}")
        server_categories = dict(cls.SERVER_CATEGORY_DEFAULTS)
        for name, value in raw_server_categories.items():
            if name not in server_categories:
                raise ValueError(f"Unknown server category: {name}")
            if not isinstance(value, bool):
                raise ValueError(f"Server category {name} must be true or false")
            server_categories[name] = value
        for name, value in (server_category_overrides or {}).items():
            if value is None:
                continue
            if name not in server_categories:
                raise ValueError(f"Unknown server category: {name}")
            server_categories[name] = bool(value)
        external = cls.expand_path(str(data.get("external_stage_path", "~/.config/cmd-cachyos-stack/stages")), home)
        motd = cls.expand_path(str(data.get("motd_user_override", "~/.motd-msg/custom-msg")), home)
        return cls(
            path=requested,
            version=int(data.get("version", 3)),
            command_prefix=configured_prefix,
            command_phrase=configured_phrase,
            profile=configured_profile,
            display_mode=configured_display,
            desktop_components=desktops,
            server_wayland_components=wayland,
            server_x11_components=x11,
            external_stage_path=external,
            motd_user_override=motd,
            stages=stages,
            container_mode=configured_container_mode,
            features=features,
            server_categories=server_categories,
            package_selections=dict(raw_packages),
            custom_rice_commands=commands,
        )

    @classmethod
    def normalize_prefix(cls, value: str):
        configured_prefix = str(value).strip().strip("-")
        if not configured_prefix:
            return "cmd"
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", configured_prefix):
            raise ValueError(f"Invalid prefix: {configured_prefix}")
        return configured_prefix

    @classmethod
    def normalize_command_phrase(cls, value):
        phrase = str(value or "").strip().strip("-")
        if not phrase:
            return ""
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", phrase):
            raise ValueError(f"Invalid command phrase: {phrase}")
        if phrase.endswith("-cli"):
            raise ValueError("command phrase must not end in -cli")
        if phrase in {"cmd-cachy", "cmd-cachy-cli"}:
            raise ValueError("command phrase cannot replace a canonical cmd-cachy command")
        return phrase

    @classmethod
    def normalize_container_mode(cls, value: str):
        configured_mode = str(value).strip()
        if configured_mode not in {"docker+podman", "docker=podman"}:
            raise ValueError(f"Invalid container mode: {configured_mode}")
        return configured_mode

    @classmethod
    def normalize_profile(cls, value: str):
        configured = str(value).strip().lower()
        if configured not in {"desktop", "server", "custom"}:
            raise ValueError(f"Invalid profile: {configured}")
        return configured

    @classmethod
    def normalize_display_mode(cls, value: str):
        configured = str(value).strip().lower()
        if configured not in {"headless", "wayland", "x11"}:
            raise ValueError(f"Invalid display mode: {configured}")
        return configured

    @classmethod
    def normalize_components(cls, value, allowed: set[str], label: str):
        if value is None:
            parts = []
        elif isinstance(value, str):
            parts = [part.strip() for part in value.split(",") if part.strip()]
        elif isinstance(value, (list, tuple, set)):
            parts = [str(part).strip() for part in value if str(part).strip()]
        else:
            raise ValueError(f"Invalid {label}: {value}")
        unknown = sorted(set(parts) - allowed)
        if unknown:
            unknown_text = ", ".join(unknown)
            raise ValueError(f"Invalid {label}: {unknown_text}")
        return list(dict.fromkeys(parts))

    @classmethod
    def expand_path(cls, value, home: Path):
        raw = str(value)
        if raw == "~":
            return home
        if raw.startswith("~/"):
            return home / raw[2:]
        return Path(raw).expanduser()

    @classmethod
    def default_path(cls, root: Path):
        installed = Path("/etc/cmd-cachyos-stack/config.yaml")
        if str(root).startswith("/usr/local/lib/cmd-cachyos-stack") and installed.exists():
            return installed
        return root / "config/stages.yaml"

    def command(self, suffix: str):
        return f"{self.command_prefix}-{suffix}"

    def custom_command(self, cli=False):
        if not self.command_phrase:
            return ""
        return f"{self.command_phrase}-cli" if cli else self.command_phrase

    @staticmethod
    def package_key(section: str, entry: dict) -> str:
        names = entry.get("candidates") or [entry.get("image", entry["name"])]
        token = re.sub(r"[^a-z0-9]+", "_", str(names[0]).lower()).strip("_")
        return f"{section}.{token}"

    def package_enabled(self, section: str, entry: dict) -> bool:
        return bool(self.package_selections.get(self.package_key(section, entry), True))

    def feature_enabled(self, name: str):
        return bool(self.features.get(name, False))

    def server_category_enabled(self, name: str):
        if self.profile != "server":
            return True
        return bool(self.server_categories.get(name, False))

    def has_graphical_session(self):
        if self.profile == "desktop":
            return bool(self.desktop_components)
        if self.profile == "server":
            return self.display_mode != "headless"
        return True

    def is_enabled(self, stage_name: str):
        base = bool(self.stages.get(stage_name, False))
        if not base:
            return False
        if self.profile == "custom":
            return base
        if stage_name == "flathub" and not self.feature_enabled("flatpak"):
            return False
        if stage_name == "extended_apps":
            return self.profile == "desktop"
        if self.profile == "server" and stage_name == "security_packages" and not self.server_category_enabled("security"):
            return False
        if self.profile == "server" and stage_name in {"containers", "incus", "distrobox", "dockhand", "vmware"} and not self.server_category_enabled("containers"):
            return False
        if stage_name in {"cosmic", "hyprland"}:
            return self.profile == "desktop" and stage_name in self.desktop_components
        if stage_name in {"sway", "labwc"}:
            return self.profile == "server" and self.display_mode == "wayland" and stage_name in self.server_wayland_components
        if stage_name in {"lxqt", "i3"}:
            return self.profile == "server" and self.display_mode == "x11" and stage_name in self.server_x11_components
        return base

    @classmethod
    def render_scalar(cls, value):
        if isinstance(value, bool):
            return str(value).lower()
        if isinstance(value, list):
            body = ", ".join(value)
            return f"[{body}]"
        return f"\"{value}\""

    def render(self):
        encoded_rice = base64.b64encode(self.custom_rice_commands.encode("utf-8")).decode("ascii")
        lines = [
            f"version: {self.version}",
            f"prefix: \"{self.command_prefix}\"",
            f"command_phrase: \"{self.command_phrase}\"",
            f"profile: \"{self.profile}\"",
            f"display_mode: \"{self.display_mode}\"",
            f"desktop_components: {self.render_scalar(self.desktop_components)}",
            f"server_wayland_components: {self.render_scalar(self.server_wayland_components)}",
            f"server_x11_components: {self.render_scalar(self.server_x11_components)}",
            f"external_stage_path: \"{self.external_stage_path}\"",
            f"motd_user_override: \"{self.motd_user_override}\"",
            f"container_mode: \"{self.container_mode}\"",
            f"custom_rice_commands_b64: \"{encoded_rice}\"",
            "features:",
        ]
        for name, enabled in self.features.items():
            lines.append(f"  {name}: {str(enabled).lower()}")
        lines.append("server_categories:")
        for name, enabled in self.server_categories.items():
            lines.append(f"  {name}: {str(enabled).lower()}")
        lines.append("package_selections:" if self.package_selections else "package_selections: {}")
        for name, enabled in sorted(self.package_selections.items()):
            lines.append(f"  {name}: {str(enabled).lower()}")
        lines.append("stages:")
        for name, enabled in self.stages.items():
            lines.append(f"  {name}: {str(enabled).lower()}")
        body = "\n".join(lines)
        return f"{body}\n"
