"""Pure profile layout and local package inventory safety regression tests."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cmd_toolchain.profile_view import profile_layout
from cmd_toolchain.package_inventory import classify, installed_packages, pacman_upgrade_command
from cmd_toolchain.tui_model import Settings, save_settings, read_settings, THEMES


class ProfilePolicyTests(unittest.TestCase):
    def test_desktop_hides_server_display_and_server_sessions(self):
        for mode in ("headless", "wayland", "x11"):
            layout = profile_layout("desktop", mode)
            self.assertTrue(layout["desktop_visible"])
            self.assertFalse(layout["server_display_visible"])
            self.assertFalse(layout["server_sessions_visible"])
            self.assertEqual(layout["server_session_options"], ())

    def test_server_shows_exactly_the_requested_display_sessions(self):
        for mode, expected in {
            "headless": (),
            "wayland": ("sway", "labwc"),
            "x11": ("lxqt", "i3"),
        }.items():
            with self.subTest(mode=mode):
                result = profile_layout("server", mode)
                self.assertFalse(result["desktop_visible"])
                self.assertTrue(result["server_display_visible"])
                self.assertEqual(result["server_session_options"], expected)

    def test_custom_shows_both_groups(self):
        result = profile_layout("custom", "x11")
        self.assertTrue(result["desktop_visible"])
        self.assertTrue(result["server_display_visible"])
        self.assertEqual(result["server_session_options"], ("lxqt", "i3"))

    def test_profile_invalid_values_rejected(self):
        for args in (("rice", "headless"), ("desktop", "kde")):
            with self.assertRaises(ValueError):
                profile_layout(*args)

    def test_stage_selections_persist_but_not_executable(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "cfg/tui.json"
            prefs = Settings(
                prefix="yaya", display_alias="denia",
                profile="server", display_mode="wayland",
                server_components=["sway"],
                stage_selections={"native_packages": True, "post_verify": False},
            )
            save_settings(prefs, path)
            restored = read_settings(path)
            self.assertEqual(restored.stage_selections, prefs.stage_selections)
            self.assertEqual(restored.profile, "server")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        with tempfile.TemporaryDirectory() as temp:
            for wrong in ({"hyprland_custom_rice": True}, {"post_verify": "yes"}, {"../etc": False}):
                with self.assertRaises(ValueError):
                    save_settings(Settings(stage_selections=wrong), Path(temp)/"settings.json")

    def test_fourteen_dark_themes(self):
        self.assertEqual(len(THEMES), 14)
        for selected in THEMES:
            self.assertEqual(Settings(theme=selected).theme, selected)


class InventoryTests(unittest.TestCase):
    def test_local_pacman_inventory_identifies_installed_versions(self):
        runner = Mock(return_value=SimpleNamespace(
            returncode=0, stdout="git 2.56.1-1\nmise 2026.11.10-1\nbtop 1.4.8-1\n"
        ))
        versions = installed_packages(runner=runner, which=lambda name: "/usr/bin/pacman")
        self.assertEqual(versions["mise"], "2026.11.10-1")
        runner.assert_called_once()
        self.assertEqual(runner.call_args.args[0], ["pacman", "-Q"])
        self.assertFalse(runner.call_args.kwargs.get("check", True))

    def test_mixed_selection_splits_missing_from_installed(self):
        result = classify(
            ["mise", "newpkg", "git", "mise"],
            {"mise": "2026.11.10", "git": "2.56"},
        )
        self.assertEqual(result.missing, ["newpkg"])
        self.assertEqual(result.installed, {"mise": "2026.11.10", "git": "2.56"})

    def test_upgrade_always_full_system_syu(self):
        self.assertEqual(pacman_upgrade_command(["mise", "git", "mise"]),
                         ["sudo", "pacman", "-Syu", "--needed", "mise", "git"])
        for names in (["../bad"], ["a;rm"]):
            with self.assertRaises(ValueError):
                pacman_upgrade_command(names)

if __name__ == "__main__":
    unittest.main()
