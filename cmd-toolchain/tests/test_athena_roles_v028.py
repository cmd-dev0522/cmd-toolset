"""Athena cyber-role integration, curated-apps naming, and safety tests."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

from cmd_toolchain.cyber_roles import (
    ROLE_IDS, ROLE_LABELS, check_roles, configured_repo_names, inventory,
    install_roles, plan_roles, role_file
)
from cmd_toolchain.tui_model import Settings, read_settings, save_settings
from cmd_toolchain.os_detect import current
from cmd_toolchain.extensions import load

try:
    from textual.widgets import Button, Checkbox
    HAS_TEXTUAL = True
except ImportError:
    HAS_TEXTUAL = False

ADAPTER = Path(__file__).resolve().parents[2] / "cmd-toolchain" / "classic" / "classic_ui.py"


class AthenaRolesModelTests(unittest.TestCase):
    def test_all_twelve_roles(self):
        self.assertEqual(len(ROLE_IDS), 12)
        self.assertEqual(len(ROLE_LABELS), 12)

    def test_invalid_or_duplicate_roles_rejected(self):
        for roles in (["unknown"], ["web", "web"], ["web", "../bad"]):
            with self.assertRaises(ValueError):
                check_roles(roles)

    def test_save_is_private_and_backward_compatible(self):
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / "settings" / "tui.json"
            save_settings(Settings(athena_roles=["blue", "web"]), file)
            self.assertEqual(read_settings(file).athena_roles, ["blue", "web"])
            self.assertEqual(file.stat().st_mode & 0o777, 0o600)
            self.assertEqual(read_settings(file).container_addons, [])

    def test_user_role_files_not_modified(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            original = root / "web"
            original.write_text("custom-upstream-role-tool\n")
            self.assertEqual(role_file("web", root), original)
            with patch("cmd_toolchain.cyber_roles.subprocess.run") as runner:
                plan_roles(["web"], which=lambda command: None,
                           repo_path=root / "pacman.conf", role_directory=root)
                self.assertEqual(original.read_text(), "custom-upstream-role-tool\n")
                runner.assert_not_called()

    def test_explicit_apply_blocked_when_prerequisites_missing(self):
        # Mock the preflight itself: never permit this legacy test to execute
        # real package-manager commands on the CachyOS host.
        with patch("cmd_toolchain.cyber_roles.plan_roles",
                   return_value={"can_apply": False, "blockers": ["test preflight"]}):
            with patch("cmd_toolchain.athena_provision.apply_athena_roles") as apply:
                with self.assertRaises(RuntimeError):
                    install_roles(["blue"], apply=True)
                apply.assert_not_called()

    def test_preview_is_never_executed(self):
        with (patch("cmd_toolchain.cyber_roles.configured_repo_names", return_value=["core", "extra"]),
              patch("cmd_toolchain.cyber_roles.subprocess.run") as runner):
            info = install_roles(["blue"], apply=False)
            self.assertFalse(info["executed"])
            self.assertTrue(info["automatically_enables_repositories"])
            self.assertIn("steps", info)
            runner.assert_not_called()

    def test_upstream_plan_matches_documented_syntax(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "pacman.conf"
            path.write_text("[core]\n[Athena]\n[blackarch]\n")
            info = plan_roles(["blue", "web"],
                which=lambda command: "/usr/bin/" + command,
                repo_path=path)
            self.assertTrue(info["can_apply"])
            self.assertEqual(info["commands"],
                             [["sudo", "cyber-toolkit", "blue"],
                              ["sudo", "cyber-toolkit", "web"]])


@unittest.skipUnless(HAS_TEXTUAL and ADAPTER.is_file(), "Textual unavailable")
class AthenaRolesUITests(unittest.IsolatedAsyncioTestCase):
    def make_app(self, settings=None):
        spec = importlib.util.spec_from_file_location("athena_roles_test", ADAPTER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.run_original_classic(
            current(), load(current()), settings or Settings(),
            _test_callback=lambda app: app)

    async def test_curated_apps_and_roles_editable(self):
        app = self.make_app(Settings(athena_roles=["blue"]))
        async with app.run_test(size=(116, 43)) as pilot:
            await pilot.pause()
            self.assertEqual(app.menu_labels.count("curated apps"), 1)
            self.assertNotIn("Curated Apps", app.menu_labels)
            app.switch_section(app.TAB_IDS.index("tab-security"))
            await pilot.pause()
            blue = app.query_one("#athena-role-blue", Checkbox)
            web = app.query_one("#athena-role-web", Checkbox)
            self.assertTrue(blue.value)
            self.assertFalse(web.disabled)
            web.value = True
            await pilot.pause()
            self.assertEqual(app.selected_athena_roles(), ["blue", "web"])
            self.assertFalse(app.query("#athena-roles-install"))
            self.assertTrue(app.query("#athena-role-console"))

    async def test_role_install_is_blocked_without_upstream(self):
        app = self.make_app()
        async with app.run_test(size=(116, 43)) as pilot:
            await pilot.pause()
            app.query_one("#athena-role-blue", Checkbox).value = True
            await pilot.pause()
            app.action_install_athena_roles()
            await pilot.pause()
            self.assertNotEqual(app.screen.__class__.__name__, "ConfirmAthenaRoles")


if __name__ == "__main__":
    unittest.main()
