"""Repository review in legacy Textual TUI (no pacman/sudo)."""
# -*- coding: utf-8 -*-
import unittest
from unittest.mock import patch
from cmd_toolchain.repository_runtime import action_plan
from test_games_group_v0221 import GamesTUITests
from cmd_toolchain.tui_model import Settings


class RepositoryReviewTUITests(unittest.IsolatedAsyncioTestCase):
    create=GamesTUITests.create

    async def test_f5_explicit_repositories_and_upgrade_are_reviewed(self):
        settings=Settings(selected=["git"],repo_setup_enabled=True,
                          repo_sources=["chaotic_aur","garuda","athena_blackarch",
                                        "nix","flatpak"],
                          configure_flatpak=True,nix_scope="multi-user")
        app=self.create(settings)
        async with app.run_test(size=(138,45)) as pilot:
            await pilot.pause()
            with patch("cmd_toolchain.installation_pipeline.plan_repository_actions", side_effect=lambda *a, **kw: action_plan(*a, **kw, repo_sections={"core", "extra"}, which=lambda _: None)):
                app.action_install_now()
                await pilot.pause()
            self.assertEqual(app.screen.__class__.__name__,"ConfirmInstall")
            text=app.screen._preview_text()
            self.assertIn("Chaotic-AUR",text)
            self.assertIn("Athena + BlackArch",text)
            self.assertIn("Garuda search-only",text)
            self.assertIn("FULL SYSTEM UPGRADE",text)
            self.assertIn("Nix daemon",text)
            self.assertIn("Flathub",text)
            app.screen.action_cancel()
            await pilot.pause()

if __name__=="__main__":
    unittest.main()
