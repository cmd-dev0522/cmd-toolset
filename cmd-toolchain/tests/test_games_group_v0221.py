"""Games group v0.2.21: catalog / TUI / confirmation regressions.

No system packages, repositories or services are changed by these tests.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from cmd_toolchain.catalog_registry import (
    GROUPS, STAGE_IDS, build_groups, load_catalog_extensions,
    load_records, stage_number, records_from_groups,
)
from cmd_toolchain.tui_model import Settings, read_settings, save_settings

ROOT=Path(__file__).resolve().parents[2]
UI=ROOT/"cmd-toolchain/classic/classic_ui.py"
EXT=ROOT/"cmd-toolchain/cmd_toolchain/data/catalog_extensions/games.json"
PACKAGES={
    "steam","steam-devices","lutris","heroic-games-launcher-bin",
    "prismlauncher","proton-cachyos-slr","proton-cachyos-native",
    "protonup-qt","protonplus","protontricks","umu-launcher","wine",
    "winetricks","gamescope","gamemode","lib32-gamemode",
    "mangohud","lib32-mangohud","goverlay","retroarch",
    "libretro-core-info","dolphin-emu","scummvm","cachyos-gaming-meta",
}

class GamesCatalogTests(unittest.TestCase):
    def test_games_group_is_seventh_subcategory_not_a_stage(self):
        self.assertEqual(len(GROUPS),7)
        self.assertEqual(GROUPS[-2],("games","Games"))
        self.assertEqual(len(STAGE_IDS),24)
        self.assertEqual(stage_number("extended_apps"),4)

    def test_24_verified_native_package_mappings_are_unique(self):
        raw=json.loads(EXT.read_text())
        got={p["candidates"][0] for p in raw["packages"]}
        self.assertEqual(got,PACKAGES)
        self.assertEqual(len(raw["packages"]),24)
        self.assertTrue(all(p["tui_section"]=="games" for p in raw["packages"]))
        self.assertTrue(all(p["stage"]=="extended_apps" for p in raw["packages"]))
        records=load_records(ROOT)
        games=[r for r in records if r.group=="games"]
        self.assertEqual(len(games),24)
        self.assertEqual({r.package for r in games},PACKAGES)
        self.assertEqual(len({r.package for r in records}),len(records))

    def test_extensibility_and_cli_group_query(self):
        from cmd_toolchain.cli import main
        try:
            process=subprocess.run(
                [str(ROOT/"cmd-toolchain/cmd-toolset-cli"),
                 "catalog","list","--group","games"],
                capture_output=True,text=True,timeout=12,check=True)
            doc=json.loads(process.stdout)
        except Exception as e:
            self.fail(str(e))
        self.assertEqual(doc["count"],24)
        self.assertEqual(doc["groups"]["games"],"Games")
        self.assertEqual({row["package"] for row in doc["records"]},PACKAGES)

    def test_setting_is_per_user_and_opt_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"tui.json"
            initial=Settings(selected=["steam","proton-cachyos-slr"])
            save_settings(initial,path)
            saved=read_settings(path)
            self.assertEqual(saved.selected,initial.selected)
            self.assertEqual(path.stat().st_mode&0o777,0o600)


try:
    from textual.widgets import Checkbox, Select, Static, Input
    from textual.widgets import ContentSwitcher
    TEXTUAL=True
except ImportError:
    TEXTUAL=False

@unittest.skipUnless(TEXTUAL and UI.is_file(),"Textual not available")
class GamesTUITests(unittest.IsolatedAsyncioTestCase):
    def create(self,settings=None):
        from cmd_toolchain.os_detect import current
        from cmd_toolchain.extensions import load
        spec=importlib.util.spec_from_file_location("ui_games_v0221",UI)
        mod=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.run_original_classic(
            current(),load(current()),settings or Settings(),
            _test_callback=lambda app: app)

    async def test_games_checkbox_navigation_search_summary_and_preview(self):
        app=self.create(Settings(selected=["steam"]))
        async with app.run_test(size=(132,46)) as pilot:
            await pilot.pause()
            self.assertEqual(len(app.APP_SUBCATEGORIES),7)
            self.assertEqual(app._curated_group_count("games"),24)
            self.assertIn(("Games","games"),app.APP_SUBCATEGORIES)
            self.assertNotIn("Rice excluded",str(app.query_one("#hotkeys",Static).render()))
            app.switch_section(app.TAB_IDS.index("tab-cli"))
            await pilot.pause()
            app.query_one("#apps-tools-view",Select).value="games"
            await pilot.pause()
            self.assertEqual(app.query_one("#tabs",ContentSwitcher).current,
                             "tab-games")
            steam=self._checkbox(app,"steam")
            slr=self._checkbox(app,"proton-cachyos-slr")
            self.assertTrue(steam.value)
            self.assertFalse(slr.value)
            slr.value=True
            await pilot.pause()
            self.assertIn("proton-cachyos-slr",app.selected_package_names())
            app.query_one("#package-search-games",Input).value="Proton"
            await pilot.pause()
            self.assertFalse(steam.display)
            self.assertTrue(slr.display)
            app.query_one("#package-search-games",Input).value=""
            await pilot.pause()
            self.assertTrue(steam.display)
            app.run_command("games")
            await pilot.pause()
            self.assertEqual(app.query_one("#tabs",ContentSwitcher).current,
                             "tab-games")
            app.action_install_now()
            await pilot.pause()
            self.assertEqual(app.screen.__class__.__name__,"ConfirmInstall")
            text=app.screen._preview_text()
            self.assertIn("pacman: steam",text)
            self.assertIn("pacman: proton-cachyos-slr",text)
            app.screen.action_cancel()
            await pilot.pause()
            self.assertNotEqual(app.screen.__class__.__name__,"ConfirmInstall")

    @staticmethod
    def _checkbox(app,package):
        for category,entries in app.package_groups["games"].items():
            for section,entry in entries:
                if entry["candidates"][0]==package:
                    return app.query_one("#"+app.package_widget_id(section,entry),
                                         Checkbox)
        raise AssertionError(package)

if __name__=="__main__":
    unittest.main()
