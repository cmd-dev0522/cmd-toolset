"""v0.2.20: CLI-style confirmation and live Textual theme integration."""
from __future__ import annotations
import sys
import unittest
from pathlib import Path

from textual.app import App, ComposeResult
from textual.containers import Vertical
from textual.widgets import Input, Static, Button
from cmd_toolchain.tui_textual import ConfirmInstall

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT / "cmd-toolchain/vendor/cmd-cachy-legacy"))
sys.path.insert(0,str(ROOT / "cmd-toolchain/classic"))
from cmdtoolkit.tui.themes import PRESETS,textual_theme
from more_themes import register_extra_themes
from addon_modal import ConfirmAddonInstall
from upgrade_modal import ConfirmSystemUpgrade
register_extra_themes(sys.modules["cmdtoolkit.tui.themes"])

class Host(App):
    def __init__(self):
        super().__init__()
        for slug in PRESETS:
            self.register_theme(textual_theme(slug,PRESETS[slug][1]))
        self.theme="cmd-cyber"

    def compose(self) -> ComposeResult:
        yield Static("Toolset screen",id="host-label")


class ModalModelTests(unittest.TestCase):
    def test_lines_not_comma_join_and_mark_deferred(self):
        screen=ConfirmInstall([
            "Native packages: 60 not installed (batches of 48)",
            "pacman: yazi",
            "pacman: lazygit",
            "DEFERRED (not installing): kiri — source build not reviewed",
        ])
        output=screen._preview_text()
        self.assertEqual(len(output.splitlines()),4)
        self.assertIn("! 04  DEFERRED",output)
        self.assertIn("+ 02  pacman: yazi",output)
        self.assertEqual(screen.packages[1],"pacman: yazi")
        self.assertNotIn("\\n",output)

    def test_large_package_preview_has_every_action(self):
        packages=[f"pacman: test-package-{n}" for n in range(60)]
        screen=ConfirmInstall(packages)
        text=screen._preview_text()
        self.assertEqual(len(text.splitlines()),60)
        self.assertIn("pacman: test-package-0",text)
        self.assertIn("pacman: test-package-59",text)
        self.assertNotIn("... plus",text)

    def test_upgrade_and_addon_are_same_terminal_modal(self):
        upgrade=ConfirmSystemUpgrade(["yazi","lazygit"])
        self.assertIsInstance(upgrade,ConfirmInstall)
        self.assertIn("FULL SYSTEM UPGRADE",upgrade._preview_text())
        self.assertIn("sudo pacman -Syu",upgrade.preview_command)
        class Plan:
            aur=True
            compose=True
        addon=ConfirmAddonInstall(["yazi"],["incus","dockhand"],Plan())
        self.assertIsInstance(addon,ConfirmInstall)
        self.assertIn("Docker socket",addon._preview_text())
        self.assertIn("Incus services",addon._preview_text())


class ModalThemeTests(unittest.IsolatedAsyncioTestCase):
    async def test_modal_inherits_live_theme_and_terminal_preview(self):
        app=Host()
        async with app.run_test(size=(112,37)) as pilot:
            screen=ConfirmInstall(["Native packages: 60 not installed",
                                   "pacman: yazi",
                                   "pacman: lazygit",
                                   "DEFERRED (not installing): kiri — no reviewed installer"])
            app.push_screen(screen)
            await pilot.pause()
            self.assertEqual(app.screen,screen)
            self.assertEqual(len(screen._preview_text().splitlines()),4)
            self.assertEqual(screen.query_one("#confirm-input",Input).has_focus,True)
            self.assertIn("DEFERRED",
                          str(screen.query_one("#confirm-packages",Static).render()))
            self.assertEqual(screen.query_one("#confirm-dialog",Vertical).styles.height.value,76)
            border_before=screen.query_one("#confirm-dialog",Vertical).styles.border_top
            background_before=screen.query_one("#confirm-dialog",Vertical).styles.background
            self.assertEqual(border_before[0],"ascii")
            self.assertEqual(len(screen.query("#confirm-buttons Button")),2)
            self.assertEqual(
                [str(b.label) for b in screen.query("#confirm-buttons Button")],
                ["EXECUTE","CANCEL"])
            self.assertTrue(
                all(b.styles.line_pad == 0 for b in
                    screen.query("#confirm-buttons Button")))

            app.theme="cmd-amber"
            await pilot.pause()
            dialog=screen.query_one("#confirm-dialog",Vertical)
            border_after=dialog.styles.border_top
            background_after=dialog.styles.background
            self.assertNotEqual(border_before[1],border_after[1])
            self.assertNotEqual(background_before,background_after)
            self.assertEqual(border_after[0],"ascii")

            screen.query_one("#confirm-input",Input).value="NOT APPLY"
            await pilot.click("#confirm-apply")
            await pilot.pause()
            self.assertIs(app.screen,screen)
            self.assertIn("AUTHORIZATION FAILED",
                          str(screen.query_one("#confirm-validation",Static).render()))
            await pilot.click("#confirm-cancel")
            await pilot.pause()
            self.assertIsNot(app.screen,screen)

    async def test_all_dark_theme_presets_style_the_dialog(self):
        app=Host()
        async with app.run_test(size=(112,35)) as pilot:
            screen=ConfirmInstall(["pacman: yazi"])
            app.push_screen(screen)
            await pilot.pause()
            dialog=screen.query_one("#confirm-dialog",Vertical)
            accent_colors=set()
            backgrounds=set()
            for slug in PRESETS:
                app.theme="cmd-"+slug
                await pilot.pause()
                accent_colors.add(str(dialog.styles.border_top[1]))
                backgrounds.add(str(dialog.styles.background))
                self.assertEqual(dialog.styles.border_top[0],"ascii")
            self.assertGreaterEqual(len(accent_colors),10)
            self.assertGreaterEqual(len(backgrounds),6)

    async def test_upgrade_and_addon_inherit_selected_theme(self):
        app=Host()
        async with app.run_test(size=(105,35)) as pilot:
            for screen in (
                ConfirmSystemUpgrade(["yazi"]),
                ConfirmAddonInstall(
                    ["yazi"],["dockhand"],
                    type("Plan",(),{"aur":False,"compose":True})()
                ),
            ):
                app.push_screen(screen)
                await pilot.pause()
                border=screen.query_one("#confirm-dialog",Vertical).styles.border_top
                self.assertEqual(border[0],"ascii")
                self.assertTrue(screen.query_one("#confirm-packages",Static))
                self.assertIn("cmd",app.theme)
                self.assertTrue(
                    all(b.styles.line_pad==0 for b in
                        screen.query("#confirm-buttons Button")))
                await pilot.click("#confirm-cancel")
                await pilot.pause()
                self.assertIsNot(app.screen,screen)

    async def test_uppercase_apply_required_on_enter(self):
        app=Host()
        async with app.run_test(size=(100,32)) as pilot:
            screen=ConfirmInstall(["pacman: mise"])
            app.push_screen(screen)
            await pilot.pause()
            control=screen.query_one("#confirm-input",Input)
            control.value="Apply"
            await pilot.press("enter")
            await pilot.pause()
            self.assertIs(app.screen,screen)
            control.value="APPLY"
            await pilot.press("enter")
            await pilot.pause()
            self.assertIsNot(app.screen,screen)


if __name__=="__main__":
    unittest.main()
