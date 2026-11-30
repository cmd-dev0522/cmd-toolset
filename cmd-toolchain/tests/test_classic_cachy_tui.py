"""Provenance and safe interaction of original CMD-Cachy Textual UI.

These tests use Textual's test driver. They never run the old installers,
enable rice, or make system package changes.
"""
import asyncio
import hashlib
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
sys.path.insert(0, str(ROOT))
ADAPTER = WORKSPACE / "cmd-toolchain/classic/classic_ui.py"
LEGACY = WORKSPACE / "cmd-toolchain/vendor/cmd-cachy-legacy"
EXPECTED_HASHES = {
    "app.py": "12c59c8bec3ff0b9b603b3758df80761a06a3fa474ff6da998b5fb553d42faec",
    "themes.py": "178f77fa50b818652ca04af1af9a61b4bdc9c412e880796938a078c9e9929afd",
    "color_picker.py": "f7fc7194e0ba54c6f1582b936238ed8b51ec27103707f0c0662aafbfddbb91ef",
    "branding.py": "718b5caefe89863342a99e99b4940d00670b67956358449811321c882abd3c69",
}
try:
    from textual.widgets import Checkbox, OptionList, Static
    HAS_TEXTUAL = True
except ModuleNotFoundError as exc:
    if exc.name not in ("textual", "rich"):
        raise
    HAS_TEXTUAL = False
from cmd_toolchain.os_detect import current
from cmd_toolchain.extensions import load
from cmd_toolchain.tui_model import Settings
from cmd_toolchain.command_aliases import CommandAliasRegistrar


@unittest.skipUnless(ADAPTER.exists() and LEGACY.exists(), "Original optional classic UI repo missing")
class SourceIdentity(unittest.TestCase):
    def test_original_files_match_actual_latest_zip(self):
        for name, expected in EXPECTED_HASHES.items():
            with self.subTest(file=name):
                file = LEGACY / "cmdtoolkit/tui" / name
                self.assertEqual(hashlib.sha256(file.read_bytes()).hexdigest(), expected)


@unittest.skipUnless(HAS_TEXTUAL and ADAPTER.exists() and LEGACY.exists(),
                     "Original optional Textual source not installed")
class ClassicTUITests(unittest.IsolatedAsyncioTestCase):
    def make_classic(self):
        spec = importlib.util.spec_from_file_location("classic_cachy_for_test", ADAPTER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        profile = current()
        return module.run_original_classic(
            profile, load(profile), Settings(),
            _test_callback=lambda app: app
        )

    async def test_old_layout_and_read_only_rice(self):
        app = self.make_classic()
        async with app.run_test(size=(115, 42)) as pilot:
            self.assertIn("tab-cli", app.TAB_IDS)
            self.assertIn("tab-themes", app.TAB_IDS)
            self.assertIn("tab-settings", app.TAB_IDS)
            self.assertNotIn("tab-hyprland", app.TAB_IDS)
            self.assertIn("cmd-toolset", str(app.query_one("#topline", Static).render()))
            self.assertTrue(app.query_one("#theme-pick-bg"))
            self.assertTrue(app.query_one("#command-input"))
            self.assertTrue(app.query_one("#nav", OptionList))
            others = [
                cb.id for cb in app.query(Checkbox)
                if cb.id and not cb.id.startswith("pkg-")
                and cb.id not in app.EDITABLE_COMPONENTS
                and not cb.id.startswith(("review-", "plan-server-", "serverpkg-", "athena-role-"))
                and cb.id not in {"stage-incus", "stage-vmware", "stage-distrobox", "stage-dockhand", "stage-podman", "stage-kiri", "feature-pixi", "feature-mise"}
                and not (cb.id.startswith("stage-")
                         and any(cb.id.removeprefix("stage-") in stages
                                 for _, stages in app.STAGE_GROUPS))
                and not cb.disabled
            ]
            self.assertEqual(others, [])
            app.run_command("rice")
            self.assertIn("moved out", str(app.query_one("#status", Static).render()))
            app.run_command("stage repositories on")
            self.assertIn("moved out", str(app.query_one("#status", Static).render()))
            self.assertEqual(app.selected_package_names(), [])

    async def test_tui_save_registers_real_per_user_prefix_and_direct_commands(self):
        spec = importlib.util.spec_from_file_location("classic_with_real_aliases", ADAPTER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory(prefix="classic-alias-save-") as tmp:
            home = Path(tmp)
            bin_dir = home / ".local/bin"
            bin_dir.mkdir(parents=True)
            for entry in ("cmd-toolset", "cmd-toolset-cli"):
                executable = bin_dir / entry
                executable.write_text("#!/bin/sh\nexit 0\n")
                executable.chmod(0o755)
            registrar = CommandAliasRegistrar(home)
            prefix = Settings(prefix="yaya", display_alias="denia")
            with patch("cmd_toolchain.command_aliases.CommandAliasRegistrar", return_value=registrar), \
                 patch("cmd_toolchain.command_aliases.shutil.which", return_value=None), \
                 patch("cmd_toolchain.tui_model.save_settings", return_value=home / "test-settings.json"):
                app = module.run_original_classic(
                    current(), load(current()), prefix,
                    _test_callback=lambda instance: instance,
                )
                async with app.run_test(size=(115, 42)) as pilot:
                    app.action_save()
                    await pilot.pause()
                    for alias in (
                        "yaya-toolset", "yaya-toolset-cli", "yaya-cachy",
                        "yaya-cachy-cli", "yaya-cmd", "yaya-cmd-cli",
                        "denia", "denia-cli",
                    ):
                        self.assertTrue((bin_dir / alias).is_symlink(), alias)
                    self.assertIn("denia-cli", str(app.query_one("#status", Static).render()))
                self.assertEqual(registrar.state_file.stat().st_mode & 0o777, 0o600)

    async def test_explicit_selection_preview_and_cancel(self):
        app = self.make_classic()
        # The first package may already be installed on the test host.
        # Exercise the missing-package preview deterministically.
        app.package_versions = {}
        with patch.object(app, "save_selection", return_value=Path("/tmp/virtual-save")):
            async with app.run_test(size=(115, 42)) as pilot:
                nav = app.query_one("#nav", OptionList)
                nav.highlighted = 2
                await pilot.pause()
                self.assertEqual(app.query_one("#tabs").current, "tab-cli")
                packages = [
                    cb for cb in app.query(Checkbox)
                    if cb.id and cb.id.startswith("pkg-")
                ]
                self.assertGreater(len(packages), 50)
                self.assertFalse(any(cb.value for cb in packages))
                packages[0].value = True
                await pilot.pause()
                self.assertEqual(len(app.selected_package_names()), 1)
                app.run_command("plan")
                self.assertIn("pacman", str(app.query_one("#status", Static).render()))
                app.action_save()
                self.assertIn("virtual-save", str(app.query_one("#status", Static).render()))
                with patch("cmd_toolchain.installation_pipeline.available_sync_packages",
                           return_value=set(app.selected_package_names())):
                    app.action_install_now()
                    await pilot.pause()
                self.assertEqual(app.screen.__class__.__name__, "ConfirmInstall")
                await pilot.click("#confirm-cancel")
                await pilot.pause()
                self.assertNotEqual(app.screen.__class__.__name__, "ConfirmInstall")

if __name__ == "__main__":
    unittest.main()
