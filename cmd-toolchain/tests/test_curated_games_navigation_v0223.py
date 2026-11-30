"""Games controls must never escape the Curated Apps command category."""
import unittest
from textual.widgets import Button, ContentSwitcher, OptionList, Select, Static
from test_games_group_v0221 import GamesTUITests


class CuratedGamesNavigationTests(unittest.IsolatedAsyncioTestCase):
    create = GamesTUITests.create

    async def test_games_is_only_visible_inside_curated_apps(self):
        app = self.create()
        async with app.run_test(size=(132, 44)) as pilot:
            await pilot.pause()
            nav = app.query_one("#nav", OptionList)
            selector = app.query_one("#apps-tools-view", Select)
            count = app.query_one("#curated-apps-count", Static)
            tabs = app.query_one("#tabs", ContentSwitcher)
            games = app.query_one("#tab-games")
            curated = app.TAB_IDS.index("tab-cli")
            other = [(i, tab) for i, tab in enumerate(app.TAB_IDS)
                     if tab != "tab-cli"]
            self.assertFalse(games.display, "Games must be hidden on initial Profile page")
            self.assertFalse(selector.display)
            shortcuts = app.query_one("#curated-group-shortcuts")
            self.assertFalse(shortcuts.display)
            self.assertEqual(len(app.query("#curated-group-shortcuts Button")), 7)
            app.switch_section(curated)
            await pilot.pause()
            self.assertTrue(shortcuts.display)
            await pilot.click("#curated-group-games")
            await pilot.pause()
            self.assertEqual(tabs.current, "tab-games")
            self.assertTrue(games.display)
            self.assertEqual(nav.highlighted, curated)
            self.assertTrue(selector.display)
            self.assertTrue(count.display)
            # Highlighting the already-active sidebar command must not
            # reset a virtual curated page back to CLI/TUI.
            app.on_option_list_option_highlighted(type("Event", (), {
                "option_list": nav, "option_index": curated})())
            self.assertEqual(tabs.current, "tab-games")
            for index, expected in other:
                app.switch_section(index)
                await pilot.pause()
                self.assertEqual(tabs.current, expected)
                self.assertFalse(games.display, f"Games leaks into {expected}")
                self.assertFalse(selector.display, expected)
                self.assertFalse(count.display, expected)
                self.assertEqual(nav.highlighted, index)
                # Simulate a delayed event from the hidden Games selector.
                selector.value = "games" if selector.value != "games" else "cli"
                await pilot.pause()
                self.assertEqual(tabs.current, expected)
                self.assertFalse(games.display, f"Games reappeared in {expected}")
                self.assertFalse(selector.display)
            app.switch_section(curated)
            await pilot.pause()
            self.assertEqual(tabs.current, "tab-games")
            self.assertTrue(games.display)
            self.assertTrue(selector.display)


if __name__ == "__main__":
    unittest.main()
