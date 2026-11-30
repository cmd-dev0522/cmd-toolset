"""v0.2.22 Games regression: real Textual tree, filtering and selection."""
import unittest
from textual.widgets import Checkbox, Select, Static, Input, ContentSwitcher
from cmd_toolchain.tui_model import Settings
from test_games_group_v0221 import GamesTUITests, PACKAGES

class GamesPageFixTests(GamesTUITests):
    async def test_games_renders_before_init_and_markup_is_literal(self):
        app=self.create(Settings(selected=["steam"]))
        async with app.run_test(size=(136,45)) as pilot:
            await pilot.pause()
            self.assertEqual(len(app.query("#tab-games Checkbox")),24)
            self.assertEqual(app.query_one("#tab-games").id,"tab-games")
            self.assertFalse(any(
                box.value for box in app.query("#tab-games Checkbox")
                if "steam" not in box.id
            ))
            app.switch_section(app.TAB_IDS.index("tab-cli"))
            await pilot.pause()
            app.query_one("#apps-tools-view",Select).value="games"
            await pilot.pause()
            self.assertEqual(app.query_one("#tabs",ContentSwitcher).current,"tab-games")
            info=[w for w in app.query("#tab-games .hint")
                  if "Steam requires" in str(w.render())]
            self.assertEqual(len(info),1)
            self.assertIn("[multilib]",str(info[0].render()))
            self.assertTrue(all(box.id.startswith("pkg-")
                                for box in app.query("#tab-games Checkbox")))
            self.assertTrue(self._checkbox(app,"steam").value)

    async def test_proton_search_shows_6_matches_not_8_and_restores(self):
        app=self.create(Settings())
        async with app.run_test(size=(136,45)) as pilot:
            await pilot.pause()
            app.switch_section(app.TAB_IDS.index("tab-cli"))
            await pilot.pause()
            app.query_one("#apps-tools-view",Select).value="games"
            await pilot.pause()
            self.assertEqual(
                str(app.query_one("#games-filter-count",Static).render()),
                "Showing 24 of 24 gaming packages.")
            app.query_one("#package-search-games",Input).value="proton"
            await pilot.pause()
            actual=[c for c in app.query("#tab-games Checkbox") if c.display]
            self.assertEqual(len(actual),6)
            self.assertEqual(str(app.query_one("#games-heading-compatibility",Static).render()),
                             "  COMPATIBILITY  / 6 matching")
            self.assertIn("Showing 6 of 24",
                          str(app.query_one("#games-filter-count",Static).render()))
            self.assertFalse(app.query_one("#cat-games-launchers").display)
            app.query_one("#package-search-games",Input).value="zzzzzznonexistent"
            await pilot.pause()
            self.assertEqual(sum(c.display for c in app.query("#tab-games Checkbox")),0)
            self.assertIn("No matches",
                          str(app.query_one("#games-filter-count",Static).render()))
            app.query_one("#package-search-games",Input).value=""
            await pilot.pause()
            self.assertEqual(sum(c.display for c in app.query("#tab-games Checkbox")),24)
            self.assertEqual(str(app.query_one("#games-heading-compatibility",Static).render()),
                             "  COMPATIBILITY  / 8 gaming tools")
            self.assertTrue(app.query_one("#cat-games-launchers").display)

    async def test_selection_survives_search_and_updates_summary_and_f5(self):
        app=self.create(Settings(selected=[]))
        async with app.run_test(size=(130,44)) as pilot:
            await pilot.pause()
            app.switch_section(app.TAB_IDS.index("tab-cli"))
            await pilot.pause()
            app.query_one("#apps-tools-view",Select).value="games"
            await pilot.pause()
            app.query_one("#package-search-games",Input).value="mangohud"
            await pilot.pause()
            box=self._checkbox(app,"mangohud")
            self.assertFalse(box.value)
            box.value=True
            await pilot.pause()
            self.assertIn("mangohud",app.selected_package_names())
            app.query_one("#package-search-games",Input).value="steam"
            await pilot.pause()
            self.assertTrue(box.value)
            self.assertFalse(box.display)
            self._checkbox(app,"steam").value=True
            await pilot.pause()
            self.assertEqual({"steam","mangohud"}.issubset(app.selected_package_names()),True)
            app.query_one("#package-search-games",Input).value=""
            await pilot.pause()
            self.assertTrue(box.display)
            self.assertTrue(box.value)
            app.switch_section(app.TAB_IDS.index("tab-stages"))
            await pilot.pause()
            app.query_one("#summary-stage-filter",Select).value="extended_apps"
            await pilot.pause()
            await pilot.pause()
            mirror="summary-"+app.package_widget_id(
                "native",next(entry for group in app.package_groups["games"].values()
                             for section,entry in group if entry["candidates"][0]=="steam"))
            self.assertTrue(app.query_one("#"+mirror,Checkbox).value)
            app.action_install_now()
            await pilot.pause()
            self.assertEqual(app.screen.__class__.__name__,"ConfirmInstall")
            plan=app.screen._preview_text()
            self.assertIn("pacman: steam",plan)
            self.assertIn("pacman: mangohud",plan)
            app.screen.action_cancel()
            await pilot.pause()

if __name__=="__main__":
    unittest.main()
