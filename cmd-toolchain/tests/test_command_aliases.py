"""Prefix and direct command alias registration (user-only and collision-safe)."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cmd_toolchain.command_aliases import CommandAliasRegistrar
from cmd_toolchain.tui_model import Settings


class TestCommandAliases(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="cmd-toolset-alias-")
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.bin = self.home / ".local/bin"
        self.bin.mkdir(parents=True)
        for name in ("cmd-toolset", "cmd-toolset-cli"):
            executable = self.bin / name
            executable.write_text("#!/bin/sh\nexit 0\n")
            executable.chmod(0o755)
        self.registrar = CommandAliasRegistrar(self.home)
        local = patch.object(self.registrar, "canonical_path", side_effect=lambda name: self.bin / name)
        local.start()
        self.addCleanup(local.stop)
        self.clean_path = patch(
            "cmd_toolchain.command_aliases.shutil.which", return_value=None
        )
        self.clean_path.start()
        self.addCleanup(self.clean_path.stop)

    def test_prefix_and_direct_alias_register_both_entrypoints(self):
        settings = Settings(prefix="yaya", display_alias="denia")
        names = self.registrar.sync(settings)
        self.assertEqual(names, {
            "yaya-toolset": "cmd-toolset",
            "yaya-toolset-cli": "cmd-toolset-cli",
            "yaya-cachy": "cmd-toolset",
            "yaya-cachy-cli": "cmd-toolset-cli",
            "yaya-cmd": "cmd-toolset",
            "yaya-cmd-cli": "cmd-toolset-cli",
            "denia": "cmd-toolset",
            "denia-cli": "cmd-toolset-cli",
        })
        for name, target in names.items():
            link = self.bin / name
            self.assertTrue(link.is_symlink(), name)
            self.assertEqual(link.readlink(), Path(target))
            self.assertTrue(self.registrar.status(settings)["aliases"][name]["installed"])
        self.assertEqual(
            self.registrar.state_file.stat().st_mode & 0o777, 0o600
        )
        self.assertEqual(self.registrar.sync(settings), names)

    def test_shared_alias_points_to_global_launcher(self):
        shared = self.home / "shared"
        shared.mkdir()
        for name in ("cmd-toolset", "cmd-toolset-cli"):
            p = shared / name
            p.write_text("#!/bin/sh\nexit 0\n")
            p.chmod(0o755)
        with patch.object(self.registrar, "canonical_path", side_effect=lambda name: shared / name):
            self.registrar.sync(Settings(prefix="shared"))
            self.assertEqual((self.bin / "shared-toolset").readlink(), shared / "cmd-toolset")

    def test_rename_removes_only_previously_managed_aliases(self):
        self.registrar.sync(Settings(prefix="yaya", display_alias="denia"))
        self.registrar.sync(Settings(prefix="nia", display_alias="newname"))
        for old in ("yaya-toolset", "yaya-toolset-cli", "yaya-cachy", "yaya-cachy-cli", "yaya-cmd", "yaya-cmd-cli", "denia", "denia-cli"):
            self.assertFalse((self.bin / old).exists(), old)
        for new in ("nia-toolset", "nia-toolset-cli", "nia-cachy", "nia-cachy-cli", "nia-cmd", "nia-cmd-cli", "newname", "newname-cli"):
            self.assertTrue((self.bin / new).is_symlink(), new)

    def test_previous_name_taken_over_is_not_deleted(self):
        self.registrar.sync(Settings(prefix="yaya"))
        link = self.bin / "yaya-toolset"
        link.unlink()
        link.write_text("unrelated user file")
        self.registrar.sync(Settings(prefix="nia"))
        self.assertEqual(link.read_text(), "unrelated user file")

    def test_collision_does_not_overwrite_or_change_existing_state(self):
        blocked = self.bin / "denia"
        blocked.write_text("original")
        with self.assertRaises(FileExistsError):
            self.registrar.sync(Settings(prefix="yaya", display_alias="denia"))
        self.assertEqual(blocked.read_text(), "original")
        self.assertFalse(self.registrar.state_file.exists())
        self.assertFalse((self.bin / "yaya-toolset").exists())

    def test_external_path_collision_is_rejected(self):
        with patch("cmd_toolchain.command_aliases.shutil.which", return_value="/usr/bin/denia"):
            with self.assertRaises(FileExistsError):
                self.registrar.sync(Settings(prefix="yaya", display_alias="denia"))
        self.assertFalse(self.registrar.state_file.exists())

    def test_no_second_user_home_is_modified(self):
        other = self.home / "other-account"
        other.mkdir()
        self.registrar.sync(Settings(prefix="yaya", display_alias="denia"))
        self.assertEqual(list(other.iterdir()), [])

    def test_canonical_command_is_never_replaced(self):
        before = (self.bin / "cmd-toolset").read_text()
        self.registrar.sync(Settings(prefix="cmd", display_alias=""))
        self.assertEqual((self.bin / "cmd-toolset").read_text(), before)
        self.assertFalse((self.bin / "cmd-toolset").is_symlink())

    def test_conflicting_alias_suffix_is_rejected(self):
        # Reusing a generated name for the same executable is harmless.
        self.assertEqual(
            len(self.registrar.desired_aliases(
                Settings(prefix="yaya", display_alias="yaya-toolset"))), 6
        )
        with self.assertRaises(ValueError):
            self.registrar.desired_aliases(Settings(prefix="yaya", display_alias="cmd-toolset-cli"))

    def test_state_symlink_rejected(self):
        other = self.home / "other-account.json"
        other.write_text('{"version":1,"aliases":{}}')
        self.registrar.state_file.parent.mkdir(parents=True)
        self.registrar.state_file.symlink_to(other)
        with self.assertRaises(ValueError):
            self.registrar.sync(Settings(prefix="nia"))
        self.assertFalse((self.bin / "nia-toolset").exists())

if __name__ == "__main__":
    unittest.main()
