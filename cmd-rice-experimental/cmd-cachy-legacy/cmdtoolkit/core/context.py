from __future__ import annotations

import getpass
import os
import pwd
from dataclasses import dataclass
from pathlib import Path

from .config import ToolkitConfig
from .runner import CommandRunner


@dataclass
class ToolkitContext:
    root: Path
    config: ToolkitConfig
    user: str
    runner: CommandRunner

    @classmethod
    def create(
        cls,
        root: Path,
        config_path=None,
        user=None,
        prefix=None,
        container_mode=None,
        command_phrase=None,
        profile=None,
        display_mode=None,
        desktop_components=None,
        server_wayland_components=None,
        server_x11_components=None,
        feature_overrides=None,
        server_category_overrides=None,
    ):
        target = user or cls.resolve_user()
        home = Path(pwd.getpwnam(target).pw_dir)
        config = ToolkitConfig.load(
            root,
            config_path,
            prefix,
            home,
            container_mode,
            command_phrase,
            profile,
            display_mode,
            desktop_components,
            server_wayland_components,
            server_x11_components,
            feature_overrides,
            server_category_overrides,
        )
        runner = CommandRunner(Path("/var/log/cmd-cachyos-stack.log"))
        return cls(root=root, config=config, user=target, runner=runner)

    @staticmethod
    def resolve_user():
        sudo_user = os.environ.get("SUDO_USER")
        if sudo_user and sudo_user != "root":
            return sudo_user
        return getpass.getuser()

    def user_home(self):
        return Path(pwd.getpwnam(self.user).pw_dir)

    def command(self, suffix: str):
        return self.config.command(suffix)

    @property
    def manifest_path(self):
        return self.root / "config/packages.json"

    @property
    def allowlist_path(self):
        return self.root / "config/garuda-allowlist.txt"

    @property
    def default_motd_path(self):
        return self.root / "extras/custom-msg"

    @property
    def state_dir(self):
        return Path("/var/lib/cmd-cachyos-stack")

    @property
    def pacman_conf(self):
        return Path("/etc/pacman.conf")
