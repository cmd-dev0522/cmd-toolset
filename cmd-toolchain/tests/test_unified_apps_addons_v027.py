"""Consolidated Apps and Tools, Odoo security, independent virtualization install."""
import importlib.util
import tempfile
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
sys.path.insert(0, str(ROOT))

from cmd_toolchain.addon_install import (
    ADDONS, AddonPlan, COMPOSE, plan_addons, execute_addon_plan,
)
from cmd_toolchain.tui_model import Settings, read_settings, save_settings
from cmd_toolchain.os_detect import current
from cmd_toolchain.extensions import load

try:
    from textual.widgets import Checkbox, Select, Input, Static
    HAS_TEXTUAL = True
except ModuleNotFoundError as error:
    if error.name not in ("textual", "rich"):
        raise
    HAS_TEXTUAL = False

ADAPTER = WORKSPACE / "cmd-toolchain/classic/classic_ui.py"


class ContainerPlanUnitTests(unittest.TestCase):
    def test_independent_incus_distrobox_native_install_plan(self):
        result = plan_addons(["incus", "distrobox"], inventory={})
        self.assertEqual(result.pacman, ["incus", "distrobox"])
        self.assertEqual(result.aur, [])
        self.assertFalse(result.compose)
        self.assertEqual(result.blocked, {})

    def test_installed_addon_skipped(self):
        result = plan_addons(
            ["incus", "distrobox"], inventory={"incus": "7.6.0"}
        )
        self.assertEqual(result.pacman, ["distrobox"])
        self.assertEqual(result.already_installed, ["incus"])

    def test_vmware_requires_aur_helper(self):
        result = plan_addons(["vmware"], inventory={}, which=lambda name: None)
        self.assertIn("vmware", result.blocked)
        self.assertFalse(result.aur)
        result = plan_addons(["vmware"], inventory={}, which=lambda name: "/usr/bin/paru")
        self.assertEqual(result.aur, ["vmware-workstation"])

    def test_dockhand_requires_live_docker_compose(self):
        runner = Mock(return_value=SimpleNamespace(returncode=0))
        plan = plan_addons(
            ["dockhand"], inventory={},
            which=lambda name: "/usr/bin/" + name,
            runner=runner,
        )
        self.assertTrue(plan.compose)
        self.assertFalse(plan.blocked)
        self.assertEqual(runner.call_count, 2)
        result = plan_addons(
            ["dockhand"], inventory={}, which=lambda name: None
        )
        self.assertIn("dockhand", result.blocked)

    def test_unknown_addon_or_shell_package_rejected(self):
        for names in (["../nope"], ["docker", "incus"]):
            with self.assertRaises(ValueError):
                plan_addons(names, inventory={})
        with self.assertRaises(ValueError):
            execute_addon_plan([], ["bad;sh"])

    def test_dockhand_compose_is_loopback_and_pinned(self):
        self.assertIn("127.0.0.1:3000:3000", COMPOSE)
        self.assertIn("fnsys/dockhand:v", COMPOSE)
        self.assertNotIn(":latest", COMPOSE)
        self.assertIn("/var/run/docker.sock:/var/run/docker.sock", COMPOSE)

    def test_optin_selection_saved_and_backward_compatible(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"cfg"/"tui.json"
            setting=Settings(
                prefix="yaya", display_alias="denia",
                container_addons=["incus", "vmware", "distrobox", "dockhand"],
            )
            save_settings(setting, path)
            self.assertEqual(read_settings(path).container_addons,
                             ["incus", "vmware", "distrobox", "dockhand"])
            data=path.read_text()
            self.assertIn('"container_addons"',data)
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
            for invalid in (["incus", "incus"],["../x"]):
                with self.assertRaises(ValueError):
                    save_settings(Settings(container_addons=invalid),path)


@unittest.skipUnless(HAS_TEXTUAL and ADAPTER.exists(), "Textual Cachy extension not installed")
class UnifiedAppsAndAddonsUI(unittest.IsolatedAsyncioTestCase):
    def make_app(self, settings=None):
        spec=importlib.util.spec_from_file_location("classic_v027_tests",ADAPTER)
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.run_original_classic(
            current(), load(current()), settings or Settings(),
            _test_callback=lambda app: app,
        )

    async def test_exact_one_apps_tools_menu_and_seven_subcategories(self):
        app=self.make_app()
        async with app.run_test(size=(116,43)) as pilot:
            await pilot.pause()
            self.assertEqual(app.menu_labels.count("curated apps"),1)
            self.assertNotIn("server",app.MENU_NAMES)
            self.assertNotIn("development",app.MENU_NAMES)
            self.assertNotIn("media",app.MENU_NAMES)
            self.assertNotIn("system",app.MENU_NAMES)
            self.assertEqual(app.menu_labels[app.TAB_IDS.index("tab-stages")],"summary")
            self.assertEqual(len(app.APP_SUBCATEGORIES),7)
            selectors=[item for item in app.query(Select) if item.id == "apps-tools-view"]
            self.assertEqual(len(selectors),1)
            app.switch_section(app.TAB_IDS.index("tab-cli"))
            await pilot.pause()
            for _,group in app.APP_SUBCATEGORIES:
                app._select_app_subcategory(group)
                await pilot.pause()
                self.assertEqual(app.query_one("#tabs").current,"tab-"+group)
            app._select_app_subcategory("development")
            app.action_next_section()
            await pilot.pause()
            self.assertEqual(app.query_one("#tabs").current,"tab-security")
            app.run_command("find bandit")
            await pilot.pause()
            self.assertEqual(app.query_one("#tabs").current,"tab-security")

    async def test_odoo_relevant_security_catalog_and_installed_text(self):
        app=self.make_app()
        async with app.run_test(size=(116,42)) as pilot:
            await pilot.pause()
            actual={
                entry["candidates"][0]
                for entries in app.package_groups["security"].values()
                for section, entry in entries
            }
            for expected in ("bandit","gitleaks","trivy","arch-audit",
                             "lynis","clamav","fail2ban","openscap"):
                self.assertIn(expected,actual)
            allpkg=[
                box for box in app.query(Checkbox)
                if box.id and box.id.startswith("pkg-")
            ]
            self.assertTrue(any("○ NOT INSTALLED" in str(x.label) for x in allpkg))
            self.assertFalse(any("○ MISSING" in str(x.label) for x in allpkg))

    async def test_server_tools_checkbox_syncs_original_package(self):
        app=self.make_app()
        async with app.run_test(size=(116,42)) as pilot:
            await pilot.pause()
            app.run_command("server")
            await pilot.pause()
            self.assertEqual(app.query_one("#tabs").current,"tab-server")
            self.assertTrue(app.query("#server-tools-search"))
            linked=app._server_widget_canonicals
            self.assertTrue(linked)
            source_id=next(iter(linked))
            mirror=app.query_one("#"+source_id,Checkbox)
            base=app.query_one("#"+linked[source_id],Checkbox)
            mirror.value=not base.value
            await pilot.pause()
            self.assertEqual(mirror.value,base.value)
            app.query_one("#server-tools-search",Input).value="postgresql"
            await pilot.pause()
            visible=[
                x for x in app.query("#server-apps-tools Checkbox")
                if x.display
            ]
            self.assertTrue(visible)
            self.assertTrue(any("PostgreSQL" in str(x.label) for x in visible))

    async def test_container_addons_editable_in_any_engine_mode_and_persist(self):
        registrar=Mock()
        registrar.sync.return_value={}
        saver=Mock(return_value=Path("/virtual/tui.json"))
        with (
            patch("cmd_toolchain.command_aliases.CommandAliasRegistrar",
                  return_value=registrar),
            patch("cmd_toolchain.tui_model.save_settings", saver),
            patch("cmd_toolchain.container_engines.read_config",
                  return_value={"mode": "kiri+docker+podman"}),
            patch("cmd_toolchain.container_engines.write_config",
                  return_value={"mode": "kiri+podman", "saved": True,
                                "applied_to_services": False}),
        ):
            app=self.make_app()
            async with app.run_test(size=(116,42)) as pilot:
                await pilot.pause()
                app.query_one("#container-mode",Select).value="kiri+podman"
                await pilot.pause()
                for addon in ADDONS:
                    box=app.query_one("#stage-"+addon,Checkbox)
                    self.assertFalse(box.disabled,addon)
                    box.value=True
                    await pilot.pause()
                    self.assertTrue(app.query_one("#review-"+addon,Checkbox).value)
                self.assertEqual(app.selected_addons(),list(ADDONS))
                app.action_save()
                await pilot.pause()
                saved=saver.call_args.args[0]
                self.assertEqual(saved.container_addons,list(ADDONS))
                self.assertEqual(saved.prefix,"cmd")
                self.assertIn("incus",saved.stage_selections)

    async def test_f5_incus_install_requires_apply_modal_and_does_not_run(self):
        app=self.make_app()
        async with app.run_test(size=(116,42)) as pilot:
            await pilot.pause()
            app.package_versions={}
            app.selected_package_names=lambda:[]
            app.query_one("#stage-incus",Checkbox).value=True
            await pilot.pause()
            app.action_install_now()
            await pilot.pause()
            self.assertEqual(app.screen.__class__.__name__,"ConfirmInstall")
            app.screen.query_one("#confirm-input",Input).value="not APPLY"
            await pilot.click("#confirm-apply")
            await pilot.pause()
            self.assertEqual(app.screen.__class__.__name__,"ConfirmInstall")
            await pilot.click("#confirm-cancel")
            await pilot.pause()
            self.assertNotEqual(app.screen.__class__.__name__,"ConfirmInstall")


if __name__ == "__main__":
    unittest.main()
