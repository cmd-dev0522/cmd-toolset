from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path


class UserCommandRegistrar:
    """Manage user-level TUI and CLI commands without changing system files."""

    CANONICAL_TUI = "cmd-cachy"
    CANONICAL_CLI = "cmd-cachy-cli"

    def __init__(self, user_home: Path):
        self.user_home = Path(user_home).expanduser()
        self.command_dir = self.user_home / ".local/bin"
        self.state_path = self.user_home / ".config/cmd-cachyos-stack/command-aliases.json"

    def available(self) -> bool:
        return all(
            (self.command_dir / name).is_file()
            and os.access(self.command_dir / name, os.X_OK)
            for name in (self.CANONICAL_TUI, self.CANONICAL_CLI)
        )

    @staticmethod
    def valid_name(name: str) -> bool:
        return isinstance(name, str) and bool(
            re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name)
        )

    def desired_aliases(self, config) -> dict[str, str]:
        aliases = {
            f"{config.command_prefix}-cachy": self.CANONICAL_TUI,
            f"{config.command_prefix}-cachy-cli": self.CANONICAL_CLI,
        }
        if config.command_phrase:
            aliases[config.command_phrase] = self.CANONICAL_TUI
            aliases[f"{config.command_phrase}-cli"] = self.CANONICAL_CLI
        aliases.pop(self.CANONICAL_TUI, None)
        aliases.pop(self.CANONICAL_CLI, None)
        if any(not self.valid_name(name) for name in aliases):
            raise ValueError("Invalid command alias")
        if len(aliases) != len(set(aliases)):
            raise ValueError("Conflicting command aliases")
        return aliases

    def read_previous(self) -> dict[str, str]:
        try:
            payload = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        value = payload.get("aliases", {}) if isinstance(payload, dict) else {}
        if not isinstance(value, dict):
            return {}
        return {
            name: target for name, target in value.items()
            if self.valid_name(name)
            and target in (self.CANONICAL_TUI, self.CANONICAL_CLI)
        }

    def is_managed_link(self, path: Path, canonical: str | None = None) -> bool:
        if not path.is_symlink():
            return False
        try:
            target = path.resolve(strict=False)
        except (OSError, RuntimeError):
            return False
        allowed = (self.CANONICAL_TUI, self.CANONICAL_CLI)
        return any(
            target == (self.command_dir / name).resolve(strict=False)
            for name in allowed if canonical is None or name == canonical
        )

    def preflight(self, config) -> dict[str, str]:
        if not self.available():
            raise FileNotFoundError(
                "User-level cmd-cachy launchers are missing in ~/.local/bin"
            )
        desired = self.desired_aliases(config)
        for alias, canonical in desired.items():
            path = self.command_dir / alias
            if (path.exists() or path.is_symlink()) and not self.is_managed_link(
                path, canonical
            ):
                raise FileExistsError(f"Command already exists and is not managed: {path}")
            external = shutil.which(alias)
            if external and Path(external) != path and not self.is_managed_link(path, canonical):
                raise FileExistsError(f"Command name is already in use: {external}")
        return desired

    def sync(self, config) -> dict[str, str]:
        desired = self.preflight(config)
        previous = self.read_previous()
        for alias in previous:
            if alias not in desired:
                path = self.command_dir / alias
                if self.is_managed_link(path, previous[alias]):
                    path.unlink()
        for alias, canonical in desired.items():
            path = self.command_dir / alias
            if not self.is_managed_link(path, canonical):
                path.symlink_to(canonical)
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.state_path.with_name(self.state_path.name + ".tmp")
        temp.write_text(
            json.dumps({"version": 1, "aliases": desired}, indent=2) + "\n",
            encoding="utf-8",
        )
        temp.chmod(0o600)
        temp.replace(self.state_path)
        return desired
