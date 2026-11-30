"""Safe per-user command registration for CMD Toolset's Textual TUI.

The permanent commands are cmd-toolset and cmd-toolset-cli. The selected
prefix and direct alias create disposable user-owned symlinks in ~/.local/bin.
No sudo, shell mutation, other-user access, or arbitrary external replacement.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import tempfile

CANONICAL_TUI = "cmd-toolset"
CANONICAL_CLI = "cmd-toolset-cli"
COMMAND_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,23}$")


class CommandAliasRegistrar:
    def __init__(self, home: Path | None = None):
        self.home = (Path(home) if home is not None else Path.home()).expanduser()
        self.bin_dir = self.home / ".local" / "bin"
        self.state_file = self.home / ".config" / "cmd-toolset" / "command-aliases.json"

    def canonical_path(self, name):
        if name not in (CANONICAL_TUI, CANONICAL_CLI):
            raise ValueError("Unrecognized canonical command")
        shared = Path("/usr/local/bin") / name
        if shared.is_symlink() and str(shared.readlink()).startswith("/opt/cmd-toolset/current/") and shared.is_file():
            return shared
        return self.bin_dir / name

    def desired_aliases(self, settings):
        prefix = settings.prefix
        direct = settings.display_alias
        if not COMMAND_RE.fullmatch(prefix) or (direct and not COMMAND_RE.fullmatch(direct)):
            raise ValueError("Invalid command prefix or direct alias")
        aliases = {}

        def assign(alias, canonical):
            if alias == canonical:
                return  # The permanent executable already provides this name.
            if alias in (CANONICAL_TUI, CANONICAL_CLI):
                raise ValueError(f"Alias conflicts with permanent CMD Toolset command: {alias}")
            if alias in aliases and aliases[alias] != canonical:
                raise ValueError(f"Conflicting prefix and direct alias: {alias}")
            aliases[alias] = canonical

        assign(f"{prefix}-toolset", CANONICAL_TUI)
        assign(f"{prefix}-toolset-cli", CANONICAL_CLI)
        # Restore the original cmd-cachy-latest.zip prefix convention as a
        # backwards-compatible alias, without exposing the old installer.
        assign(f"{prefix}-cachy", CANONICAL_TUI)
        assign(f"{prefix}-cachy-cli", CANONICAL_CLI)
        # Older customized CMD prefixes also used <prefix>-cmd.
        if prefix != "cmd":
            assign(f"{prefix}-cmd", CANONICAL_TUI)
            assign(f"{prefix}-cmd-cli", CANONICAL_CLI)
        if direct:
            assign(direct, CANONICAL_TUI)
            assign(f"{direct}-cli", CANONICAL_CLI)
        return aliases

    def _is_ours(self, name, target):
        file = self.bin_dir / name
        if not file.is_symlink():
            return False
        # Resolve target from the link path; accept only links that point to our
        # current permanent executable, never a random script elsewhere.
        return file.resolve(strict=False) == self.canonical_path(target).resolve(strict=False)

    def previous(self):
        if self.state_file.is_symlink():
            raise ValueError("Refusing symlinked alias state file")
        try:
            data = json.loads(self.state_file.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        if not isinstance(data, dict) or data.get("version") != 1:
            raise ValueError("Malformed command alias state")
        aliases = data.get("aliases", {})
        if not isinstance(aliases, dict):
            raise ValueError("Malformed command alias list")
        return {
            alias: target for alias, target in aliases.items()
            if isinstance(alias, str) and COMMAND_RE.fullmatch(alias)
            and target in (CANONICAL_TUI, CANONICAL_CLI)
        }

    def preflight(self, settings):
        if self.bin_dir.is_symlink() or self.state_file.parent.is_symlink():
            raise ValueError("Refusing symlinked user configuration directory")
        for canonical in (CANONICAL_TUI, CANONICAL_CLI):
            file = self.canonical_path(canonical)
            if not file.is_file() or not os.access(file, os.X_OK):
                raise FileNotFoundError(f"Permanent CMD Toolset command unavailable: {file}")
        desired = self.desired_aliases(settings)
        previous = self.previous()
        for alias, target in desired.items():
            path = self.bin_dir / alias
            if path.exists() or path.is_symlink():
                if not self._is_ours(alias, target):
                    raise FileExistsError(f"Refusing to replace an unrelated command: {path}")
            external = shutil.which(alias)
            if external and Path(external).absolute() != path.absolute():
                # If another PATH directory provides that name, do not hijack it.
                raise FileExistsError(f"Command name already exists on PATH: {external}")
        return desired, previous

    def sync(self, settings):
        desired, previous = self.preflight(settings)
        self.state_file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if not self.bin_dir.is_dir():
            self.bin_dir.mkdir(parents=True, exist_ok=True, mode=0o755)
        # Create new aliases before retiring old aliases. Every symlink uses
        # a canonical relative target and is bounded to this user's .local/bin.
        made = []
        try:
            for alias, target in desired.items():
                path = self.bin_dir / alias
                if not path.is_symlink():
                    canonical = self.canonical_path(target)
                    path.symlink_to(target if canonical.parent == self.bin_dir else canonical)
                    made.append(path)
            descriptor, temp = tempfile.mkstemp(
                prefix=".command-aliases-", dir=self.state_file.parent
            )
            try:
                os.fchmod(descriptor, 0o600)
                with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                    json.dump({"version": 1, "aliases": desired}, stream, indent=2)
                    stream.write("\n")
                Path(temp).replace(self.state_file)
            finally:
                Path(temp).unlink(missing_ok=True)
        except Exception:
            for path in made:
                if path.is_symlink():
                    path.unlink()
            raise
        for alias, target in previous.items():
            if alias not in desired and self._is_ours(alias, target):
                (self.bin_dir / alias).unlink()
        return desired

    def status(self, settings):
        desired = self.desired_aliases(settings)
        return {
            "scope": str(self.home),
            "canonical": [CANONICAL_TUI, CANONICAL_CLI],
            "aliases": {
                name: {
                    "target": target,
                    "installed": self._is_ours(name, target),
                } for name, target in desired.items()
            },
        }
