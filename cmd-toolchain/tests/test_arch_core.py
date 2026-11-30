import unittest
from types import SimpleNamespace
from unittest.mock import patch
from cmd_toolchain.os_detect import detect
from cmd_toolchain.repository_setup import sources_for
from cmd_toolchain.repository_runtime import action_plan
from cmd_toolchain.catalog_registry import load_records
from cmd_toolchain.kali_purple import inventory
from cmd_toolchain.tui_model import Settings, load_catalog

class ArchCoreTests(unittest.TestCase):
    def test_core_sources_on_every_arch_variant(self):
        for name in ("arch", "cachyos", "athena", "endeavouros"):
            profile = detect({"ID": name})
            self.assertTrue({"chaotic_aur", "athena_blackarch"} <= dict(sources_for(profile)).keys())
            self.assertNotIn("garuda", dict(sources_for(profile)))
            self.assertTrue(load_catalog(profile))
            plan = action_plan(["chaotic_aur", "athena_blackarch"], enabled=True,
                               profile=profile, repo_sections={"core"}, which=lambda _: None)
            self.assertEqual([x["id"] for x in plan["actions"]], ["chaotic_aur", "athena_blackarch"])
            self.assertTrue(plan["requires_full_upgrade"])
    def test_garuda_requires_cachy_extension(self):
        with patch("cmd_toolchain.extensions.load", return_value=None):
            p = action_plan(["chaotic_aur", "garuda"], enabled=True,
                            profile=detect({"ID":"arch"}), repo_sections={"core"}, which=lambda _: None)
        self.assertIn("repository:garuda",p["deferred"])
        self.assertNotIn("garuda", [x["id"] for x in p["actions"]])
        self.assertIn("garuda", dict(sources_for(detect({"ID":"cachyos"}), SimpleNamespace(EXTENSION_ID="cachyos"))))
    def test_core_catalog_independent(self):
        self.assertGreater(len(load_records("/nonexistent")),100)
        self.assertGreaterEqual(inventory()["count"],141)

class MainTUI(unittest.IsolatedAsyncioTestCase):
    async def test_repository_and_security_controls(self):
        from cmd_toolchain.tui_textual import CMDToolsetTextual
        from cmd_toolchain.tui_model import SECTIONS
        from textual.widgets import Checkbox, Input
        profile = detect({"ID":"arch"})
        app = CMDToolsetTextual(profile,None,Settings(),load_catalog(profile))
        async with app.run_test(size=(125,40)) as pilot:
            await app.show_section(SECTIONS.index("Repositories"))
            await pilot.pause()
            self.assertEqual(len(app.query("#repo-garuda")),0)
            app.query_one("#repo-enabled",Checkbox).value=True
            app.query_one("#repo-chaotic_aur",Checkbox).value=True
            app.query_one("#repo-athena_blackarch",Checkbox).value=True
            await pilot.pause()
            self.assertTrue(app.settings.repo_setup_enabled)
            self.assertIn("chaotic_aur",app.settings.repo_sources)
            self.assertIn("athena_blackarch",app.settings.repo_sources)
            await app.show_section(SECTIONS.index("Kali Purple"))
            await pilot.pause()
            app.query_one("#filter",Input).value="wireshark"
            await pilot.pause()
            tool = app.query("Checkbox").first()
            tool.value=True
            await pilot.pause()
            self.assertIn(tool.id.removeprefix("purple-"),app.settings.kali_purple_tools)
            await app.show_section(SECTIONS.index("Athena roles"))
            await pilot.pause()
            app.query_one("#role-blue",Checkbox).value=True
            await pilot.pause()
            self.assertIn("blue",app.settings.athena_roles)
            self.assertEqual(app._selection()["action"],"install_selection")

class CommonClassicUI(unittest.IsolatedAsyncioTestCase):
    async def test_classic_arch_core_no_garuda_or_rice(self):
        import importlib.util
        from pathlib import Path
        from textual.widgets import Checkbox
        path = Path(__file__).resolve().parents[1] / "classic/classic_ui.py"
        spec = importlib.util.spec_from_file_location("common_classic_test", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        app = mod.run_original_classic(detect({"ID":"arch"}), None, Settings(),
                                       _test_callback=lambda a:a)
        async with app.run_test(size=(132,42)) as pilot:
            await pilot.pause()
            self.assertNotIn("tab-hyprland",app.TAB_IDS)
            self.assertFalse(app.query_one("#feature-garuda",Checkbox).display)
            self.assertTrue(app.query_one("#feature-garuda",Checkbox).disabled)
            app.query_one("#stage-repositories",Checkbox).value=True
            await pilot.pause()
            app.query_one("#feature-chaotic_aur",Checkbox).value=True
            app.query_one("#feature-athena",Checkbox).value=True
            await pilot.pause()
            self.assertIn("chaotic_aur",app.selected_repo_sources())
            self.assertIn("athena_blackarch",app.selected_repo_sources())
            self.assertNotIn("garuda",app.selected_repo_sources())
