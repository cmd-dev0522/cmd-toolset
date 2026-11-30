"""True Textual widget checks for dynamic profiles, summary, themes and upgrades.

No packages, engines, repository stages or greeters are installed by tests.
"""
import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
WORKSPACE = ROOT.parent
ADAPTER = WORKSPACE / "cmd-toolchain/classic/classic_ui.py"
try:
    from textual.widgets import Checkbox, Select, Input, Static
except ModuleNotFoundError as error:
    if error.name not in ("textual", "rich"):
        raise
    HAS_TEXTUAL = False
else:
    HAS_TEXTUAL = True

from cmd_toolchain.os_detect import current
from cmd_toolchain.extensions import load
from cmd_toolchain.tui_model import Settings

@unittest.skipUnless(HAS_TEXTUAL and ADAPTER.is_file(),
                     "Textual or optional Cachy extension is unavailable")
class TestClassicDynamicUI(unittest.IsolatedAsyncioTestCase):
    def make_app(self, settings=None):
        spec = importlib.util.spec_from_file_location("classic_v026_test", ADAPTER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.run_original_classic(
            current(), load(current()), settings or Settings(),
            _test_callback=lambda app: app,
        )

    async def test_profile_switch_reflows_sessions(self):
        app = self.make_app()
        async with app.run_test(size=(122, 45)) as pilot:
            await pilot.pause()
            profile=app.query_one("#profile",Select)
            display=app.query_one("#display-mode",Select)
            desktop=app.query_one("#desktop-cosmic", Checkbox).parent.parent
            server=app.query_one("#server-plan-sessions")
            self.assertTrue(desktop.display)
            self.assertFalse(display.parent.display)
            self.assertFalse(server.display)
            profile.value="server"
            await pilot.pause()
            self.assertFalse(desktop.display)
            self.assertTrue(display.parent.display)
            self.assertTrue(server.display)
            self.assertTrue(all(
                not app.query_one("#plan-server-"+name,Checkbox).display
                for name in ("sway","labwc","lxqt","i3")
            ))
            display.value="wayland"
            await pilot.pause()
            self.assertTrue(all(
                app.query_one("#plan-server-"+name,Checkbox).display
                for name in ("sway","labwc")
            ))
            self.assertTrue(all(
                not app.query_one("#plan-server-"+name,Checkbox).display
                for name in ("lxqt","i3")
            ))
            display.value="x11"
            await pilot.pause()
            self.assertTrue(all(
                app.query_one("#plan-server-"+name,Checkbox).display
                for name in ("lxqt","i3")
            ))
            self.assertTrue(all(
                not app.query_one("#plan-server-"+name,Checkbox).display
                for name in ("sway","labwc")
            ))
            profile.value="custom"
            await pilot.pause()
            self.assertTrue(desktop.display)
            self.assertTrue(display.parent.display)
            self.assertTrue(server.display)
            self.assertFalse(app.query_one("#plan-server-lxqt",Checkbox).disabled)
            self.assertTrue(app.query_one("#stage-search",Input))

    async def test_summary_is_searchable_editable_and_saved_as_plan(self):
        alias_manager=Mock()
        alias_manager.sync.return_value={}
        saver=Mock(return_value=Path("/virtual/saved.json"))
        with (patch("cmd_toolchain.command_aliases.CommandAliasRegistrar",
                    return_value=alias_manager),
              patch("cmd_toolchain.tui_model.save_settings", saver)):
            app=self.make_app()
            async with app.run_test(size=(122,45)) as pilot:
                await pilot.pause()
                self.assertIn("summary", app.MENU_NAMES)
                self.assertIn("summary", app.menu_labels[app.TAB_IDS.index("tab-stages")])
                names=[x for x in app.query(Checkbox)
                       if x.id and x.id.startswith("review-")]
                self.assertEqual(len(names),24)
                self.assertTrue(all(not x.disabled for x in names))
                app.query_one("#stage-search",Input).value="containers"
                await pilot.pause()
                self.assertLess(sum(x.display for x in names),len(names))
                self.assertGreater(sum(x.display for x in names),0)
                target=app.query_one("#review-containers",Checkbox)
                target.value=not target.value
                await pilot.pause()
                expected=target.value
                app.action_save()
                await pilot.pause()
                saved=saver.call_args.args[0]
                self.assertEqual(saved.stage_selections["containers"],expected)
                self.assertEqual(len(saved.stage_selections),24)
                alias_manager.sync.assert_called_once()
                self.assertIn("no legacy", str(app.query_one("#stage-summary-count",Static).render()))

    async def test_fourteen_high_contrast_themes_and_installed_labels(self):
        app=self.make_app()
        async with app.run_test(size=(118,45)) as pilot:
            await pilot.pause()
            from cmdtoolkit.tui.themes import PRESETS,validate_palette
            self.assertEqual(len(PRESETS),14)
            for label, palette in PRESETS.values():
                validate_palette(palette)
            app.query_one("#theme-preset",Select).value="nord"
            await pilot.pause()
            self.assertEqual(app.theme_choice,"nord")
            installed=[x for x in app.query(Checkbox)
                       if x.id and x.id.startswith("pkg-")
                       and "✓ INSTALLED" in str(x.label)]
            missing=[x for x in app.query(Checkbox)
                     if x.id and x.id.startswith("pkg-")
                     and "○ NOT INSTALLED" in str(x.label)]
            self.assertTrue(installed)
            self.assertTrue(missing)
            self.assertTrue(any("mise" in str(x.label).lower() for x in installed))

    async def test_install_skips_installed_but_upgrade_needs_separate_confirmation(self):
        app=self.make_app()
        async with app.run_test(size=(122,45)) as pilot:
            await pilot.pause()
            app.package_versions={"mise":"2026.11.10"}
            app.selected_package_names=lambda: ["mise"]
            app.action_install_now()
            await pilot.pause()
            self.assertNotEqual(app.screen.__class__.__name__,"ConfirmInstall")
            self.assertIn("already installed",str(app.query_one("#status",Static).render()))
            app.selected_package_names=lambda: ["mise","missingpkg"]
            app.run_command("plan")
            self.assertIn("INSTALL 1 NOT INSTALLED",str(app.query_one("#status",Static).render()))
            with patch("cmd_toolchain.installation_pipeline.available_sync_packages", return_value={"missingpkg"}):
                app.action_install_now()
                await pilot.pause()
            self.assertEqual(app.screen.__class__.__name__,"ConfirmInstall")
            self.assertTrue(any("missingpkg" in item for item in app.screen.packages))
            await pilot.click("#confirm-cancel")
            await pilot.pause()
            app.run_command("upgrade-plan")
            self.assertIn("pacman -Syu",str(app.query_one("#status",Static).render()))
            app.action_upgrade_now()
            await pilot.pause()
            self.assertEqual(app.screen.__class__.__name__,"ConfirmSystemUpgrade")
            app.screen.query_one("#confirm-input",Input).value="incorrect"
            await pilot.click("#confirm-apply")
            await pilot.pause()
            self.assertEqual(app.screen.__class__.__name__,"ConfirmSystemUpgrade")
            await pilot.click("#confirm-cancel")
            await pilot.pause()
            self.assertNotEqual(app.screen.__class__.__name__,"ConfirmSystemUpgrade")

if __name__=="__main__":
    unittest.main()
