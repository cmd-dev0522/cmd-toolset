"""CMD Toolset's dual command contract and standalone TUI state tests."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cmd_toolchain.os_detect import detect
from cmd_toolchain import tui
from cmd_toolchain import tui_model as model
from cmd_toolchain.extensions import load

class TestToolsetTUI(unittest.TestCase):
    def test_tui_and_cli_entrypoints_differ(self):
        script = (ROOT / "cmd-toolset").read_text()
        headless = (ROOT / "cmd-toolset-cli").read_text()
        self.assertIn("cmd_toolchain.tui", script)
        self.assertIn("cmd_toolchain.cli", headless)
        self.assertNotIn("cmd_toolchain.cli", script)

    def test_tui_read_only_check(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = tui.main(["--check"])
        self.assertEqual(code, 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report["command"], "cmd-toolset")
        self.assertEqual(report["headless_command"], "cmd-toolset-cli")
        self.assertFalse(report["rice_installer_enabled"])
        self.assertEqual(report["configuration_scope"], "per-user")
        self.assertIn("Native packages", report["sections"])

    def test_unsupported_noninteractive_cli_usage(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            rc = tui.main(["install", "git"])
        self.assertEqual(rc, 2)
        self.assertIn("cmd-toolset-cli", err.getvalue())

    def test_catalog_loader_works_on_all_arch_variants(self):
        profile = detect({"ID": "cachyos"})
        packages = model.load_catalog(profile)
        self.assertTrue(packages)
        self.assertIn("Native packages", {p.category for p in packages})
        self.assertTrue(all(model.PACKAGE_NAME.fullmatch(p.package) for p in packages))
        self.assertTrue(model.load_catalog(detect({"ID": "arch"})))
        self.assertTrue(model.load_catalog(detect({"ID": "athena"})))

    def test_settings_are_per_user_and_0600(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "private" / "tui.json"
            s = model.Settings(prefix="denia", theme="amber", selected=["mise", "git"])
            model.save_settings(s, path)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            other = model.read_settings(path)
            self.assertEqual(other.prefix, "denia")
            self.assertEqual(other.selected, ["mise", "git"])
            self.assertEqual(other.theme, "amber")

    def test_settings_refuse_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            original = Path(temp) / "other"
            original.write_text("unchanged")
            link = Path(temp) / "tui.json"
            link.symlink_to(original)
            with self.assertRaises(ValueError):
                model.save_settings(model.Settings(), link)
            self.assertEqual(original.read_text(), "unchanged")

    def test_prefix_changes_banner_but_never_command_name(self):
        profile = detect({"ID": "cachyos"})
        settings = model.Settings(prefix="nia", theme="forest")
        banner = model.banner(settings, profile)
        self.assertTrue(banner.startswith("NIA ::"))
        report = model.ui_summary(profile, settings, load(profile), [])
        self.assertEqual(report["command"], "cmd-toolset")
        self.assertEqual(report["headless_command"], "cmd-toolset-cli")

    def test_invalid_packages_and_themes_rejected(self):
        for value in (model.Settings(prefix="../../x"),
                      model.Settings(theme="light"),
                      model.Settings(selected=["sudo;rm"])):
            with self.assertRaises(ValueError):
                model.check_settings(value)

    def test_package_selection_deduplicates(self):
        self.assertEqual(model.selected_packages(
            model.Settings(selected=["git", "mise", "git"])), ["git", "mise"])

if __name__ == "__main__":
    unittest.main()
