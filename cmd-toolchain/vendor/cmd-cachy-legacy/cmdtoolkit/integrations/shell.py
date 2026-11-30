from __future__ import annotations

import json
import os
import pwd
import shutil
from pathlib import Path

from cmdtoolkit.shells import ShellIntegration


class IntegrationManager:
    fixed_aliases = ["mirrorxx", "rbm", "rcm", "init-keys"]
    canonical_tui = "cmd-cachy"
    canonical_cli = "cmd-cachy-cli"

    def __init__(self, context):
        self.context = context
        self.runner = context.runner
        self.shells = ShellIntegration(context)

    @property
    def library_path(self):
        return Path("/usr/local/lib/cmd-cachyos-stack")

    @property
    def system_config_path(self):
        return Path("/etc/cmd-cachyos-stack/config.yaml")

    @property
    def command_state_path(self):
        return self.context.state_dir / "command-prefix.json"

    def prefixed_tui_aliases(self, prefix=None):
        selected = prefix or self.context.config.command_prefix
        return [f"{selected}-cachy"]

    def prefixed_cli_aliases(self, prefix=None):
        selected = prefix or self.context.config.command_prefix
        return [f"{selected}-cachy-cli", f"{selected}-motd", f"{selected}-role", f"{selected}-tui-init"]

    def prefixed_aliases(self, prefix=None):
        return [*self.prefixed_tui_aliases(prefix), *self.prefixed_cli_aliases(prefix)]

    def custom_tui_aliases(self, phrase=None):
        selected = self.context.config.command_phrase if phrase is None else phrase
        return [selected] if selected else []

    def custom_cli_aliases(self, phrase=None):
        selected = self.context.config.command_phrase if phrase is None else phrase
        return [f"{selected}-cli"] if selected else []

    def legacy_prefixed_aliases(self, prefix=None):
        selected = prefix or self.context.config.command_prefix
        return [f"{selected}-toolkit"]

    def install_library(self):
        self.library_path.mkdir(parents=True, exist_ok=True)
        if self.context.root.resolve() != self.library_path.resolve():
            shutil.copytree(
                self.context.root,
                self.library_path,
                dirs_exist_ok=True,
                ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"),
            )
        tui = self.library_path / "cmd_cachy.py"
        cli = self.library_path / "cmd_cachy_cli.py"
        legacy = self.library_path / "cmd_toolkit.py"
        legacy.unlink(missing_ok=True)
        tui.chmod(0o755)
        cli.chmod(0o755)
        return tui, cli

    def previous_state(self):
        if not self.command_state_path.exists():
            return {"prefix": "cmd", "command_phrase": ""}
        try:
            payload = json.loads(self.command_state_path.read_text())
        except Exception:
            return {"prefix": "cmd", "command_phrase": ""}
        return {
            "prefix": payload.get("prefix") or payload.get("command_prefix") or "cmd",
            "command_phrase": payload.get("command_phrase") or "",
        }

    def previous_prefix(self):
        return self.previous_state()["prefix"]

    def persist_state(self):
        self.context.state_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "prefix": self.context.config.command_prefix,
            "command_phrase": self.context.config.command_phrase,
        }
        self.command_state_path.write_text(f"{json.dumps(payload, indent=2)}\n")

    def persist_config(self):
        self.system_config_path.parent.mkdir(parents=True, exist_ok=True)
        self.system_config_path.write_text(self.context.config.render())
        self.system_config_path.chmod(0o644)

    def managed_target(self, path: Path):
        if not path.is_symlink():
            return False
        try:
            target = path.resolve(strict=False)
        except OSError:
            return False
        return target.parent == self.library_path and target.name in {"cmd_cachy.py", "cmd_cachy_cli.py", "cmd_toolkit.py"}

    def remove_managed_alias(self, usrbin: Path, name: str):
        if name in {self.canonical_tui, self.canonical_cli}:
            return
        path = usrbin / name
        if self.managed_target(path):
            path.unlink(missing_ok=True)

    def link_alias(self, usrbin: Path, name: str, target: Path):
        path = usrbin / name
        if path.exists() or path.is_symlink():
            if self.managed_target(path):
                path.unlink(missing_ok=True)
            else:
                raise RuntimeError(f"Refusing to overwrite unrelated command: {path}")
        path.symlink_to(target)

    def install_aliases(self, tui: Path, cli: Path):
        usrbin = Path("/usr/local/bin")
        usrbin.mkdir(parents=True, exist_ok=True)
        previous = self.previous_state()
        stale = [
            *self.prefixed_aliases(previous["prefix"]),
            *self.custom_tui_aliases(previous["command_phrase"]),
            *self.custom_cli_aliases(previous["command_phrase"]),
            *self.legacy_prefixed_aliases(previous["prefix"]),
            *self.legacy_prefixed_aliases(),
            "cmd-cachyos-stack",
        ]
        active = {
            self.canonical_tui,
            self.canonical_cli,
            *self.prefixed_aliases(),
            *self.custom_tui_aliases(),
            *self.custom_cli_aliases(),
            *self.fixed_aliases,
        }
        for name in stale:
            if name not in active:
                self.remove_managed_alias(usrbin, name)
        tui_aliases = {self.canonical_tui, *self.prefixed_tui_aliases(), *self.custom_tui_aliases()}
        cli_aliases = {self.canonical_cli, *self.prefixed_cli_aliases(), *self.custom_cli_aliases(), *self.fixed_aliases}
        for name in sorted(tui_aliases):
            self.link_alias(usrbin, name, tui)
        for name in sorted(cli_aliases):
            self.link_alias(usrbin, name, cli)
        for name in {*self.legacy_prefixed_aliases(previous["prefix"]), *self.legacy_prefixed_aliases()}:
            self.remove_managed_alias(usrbin, name)
        self.persist_state()

    def install_shell_hooks(self):
        bash_hook = Path("/etc/profile.d/cmd-cachyos-stack.sh")
        bash_hook.write_text(self.shells.render("bash"))
        bash_hook.chmod(0o644)
        bashrc = Path("/etc/bash.bashrc")
        bash_source = f"[[ -r {bash_hook} ]] && . {bash_hook}"
        current_bash = bashrc.read_text(errors="ignore") if bashrc.exists() else ""
        if bash_source not in current_bash:
            with bashrc.open("a") as handle:
                handle.write(f"\n{bash_source}\n")
        fish_dir = Path("/etc/fish/conf.d")
        fish_dir.mkdir(parents=True, exist_ok=True)
        fish_hook = fish_dir / "cmd-cachyos-stack.fish"
        fish_hook.write_text(self.shells.render("fish"))
        zsh_dir = Path("/etc/zsh")
        zsh_dir.mkdir(parents=True, exist_ok=True)
        zsh_hook = zsh_dir / "cmd-cachyos-stack.zsh"
        zsh_hook.write_text(self.shells.render("zsh"))
        zshrc = zsh_dir / "zshrc"
        zsh_source = f"source {zsh_hook}"
        current_zsh = zshrc.read_text(errors="ignore") if zshrc.exists() else ""
        if zsh_source not in current_zsh:
            with zshrc.open("a") as handle:
                handle.write(f"\n{zsh_source}\n")

    def install_cyber_toolkit_proxy(self, cli: Path):
        upstream = Path("/usr/bin/cyber-toolkit")
        proxy = Path("/usr/local/bin/cyber-toolkit")
        if upstream.exists():
            if proxy.exists() or proxy.is_symlink():
                if self.managed_target(proxy):
                    proxy.unlink(missing_ok=True)
                else:
                    raise RuntimeError(f"Refusing to overwrite unrelated command: {proxy}")
            proxy.symlink_to(cli)

    def ensure_override_directory_owner(self):
        override = self.context.config.motd_user_override
        if not override.parent.exists():
            return
        user_info = pwd.getpwnam(self.context.user)
        try:
            os.chown(override.parent, user_info.pw_uid, user_info.pw_gid)
        except PermissionError:
            return

    def install(self):
        tui, cli = self.install_library()
        self.persist_config()
        self.install_aliases(tui, cli)
        self.install_shell_hooks()
        self.install_cyber_toolkit_proxy(cli)
        self.ensure_override_directory_owner()
        return 0
