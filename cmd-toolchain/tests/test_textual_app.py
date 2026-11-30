"""Textual widget interaction tests, skipped if only headless CLI is installed."""
import asyncio
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    from textual.widgets import Checkbox, Input, Static
    from cmd_toolchain import tui_textual
except ModuleNotFoundError as exc:
    if exc.name not in ("textual", "rich"):
        raise
    HAS_TEXTUAL = False
else:
    HAS_TEXTUAL = True

from cmd_toolchain.os_detect import current
from cmd_toolchain.extensions import load
from cmd_toolchain.tui_model import Settings, load_catalog

@unittest.skipUnless(HAS_TEXTUAL, "Textual TUI optional dependency not installed")
class TestTextualUI(unittest.IsolatedAsyncioTestCase):
    def make_app(self):
        profile = current()
        return tui_textual.CMDToolsetTextual(
            profile, load(profile), Settings(), load_catalog(profile)
        )

    async def test_packages_preview_and_cancellation(self):
        app = self.make_app()
        async with app.run_test(size=(110, 35)) as pilot:
            await pilot.press("2")
            await pilot.pause()
            self.assertEqual(app.section, 1)
            options = list(app.query(Checkbox))
            self.assertTrue(options)
            options[0].value = True
            await pilot.pause()
            self.assertTrue(app.settings.selected)
            await pilot.click("#preview")
            await pilot.pause()
            message = str(app.query_one("#status", Static).render())
            self.assertIn("sudo pacman", message)
            await pilot.click("#install")
            await pilot.pause()
            self.assertEqual(app.screen.__class__.__name__, "ConfirmInstall")
            app.screen.query_one("#confirm-input", Input).value = "not APPLY"
            await pilot.click("#confirm-apply")
            await pilot.pause()
            self.assertEqual(app.screen.__class__.__name__, "ConfirmInstall")
            await pilot.click("#confirm-cancel")
            await pilot.pause()
            self.assertNotEqual(app.screen.__class__.__name__, "ConfirmInstall")
        self.assertIsNone(app.result_packages)

    async def test_per_user_prefix_and_dark_theme(self):
        app = self.make_app()
        with patch.object(tui_textual, "save_settings") as save:
            async with app.run_test(size=(110, 35)) as pilot:
                await pilot.press("9")
                await pilot.pause()
                self.assertEqual(app.section, 8)
                app.query_one("#prefix", Input).value = "nia"
                await pilot.pause()
                self.assertEqual(app.settings.prefix, "nia")
                await pilot.click("#theme")
                await pilot.pause()
                self.assertEqual(app.settings.theme, "midnight")
                await pilot.click("#save")
                await pilot.pause()
                save.assert_called_once()
                self.assertEqual(save.call_args[0][0].prefix, "nia")

if __name__ == "__main__":
    unittest.main()
