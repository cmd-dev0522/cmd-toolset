"""v0.2.9 curated apps, repository plan and complete stage summary tests."""
from __future__ import annotations
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

from cmd_toolchain.catalog_registry import (
    GROUPS, STAGE_IDS, load_catalog_extensions,
    load_records, stage_number, build_groups, records_from_groups,
)
from cmd_toolchain.repository_setup import (
    SOURCE_IDS, plan, validate,
)
from cmd_toolchain.tui_model import (
    Settings, read_settings, save_settings,
)
from cmd_toolchain.os_detect import current
from cmd_toolchain.extensions import load

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "cmd-toolchain/classic/classic_ui.py"
try:
    from textual.widgets import Checkbox, Select, Static, Input
    HAS_TEXTUAL = True
except ImportError:
    HAS_TEXTUAL = False


class RegistryTests(unittest.TestCase):
    def test_groups_and_stages_stable(self):
        self.assertEqual(len(GROUPS), 7)
        self.assertEqual(len(STAGE_IDS), 24)
        self.assertEqual(stage_number("repositories"), 1)
        self.assertEqual(stage_number("services"), 22)
        records = load_records(ROOT)
        self.assertGreaterEqual(len(records), 100)
        self.assertTrue(all(r.stage_number >= 1 for r in records))
        self.assertEqual(len({r.package for r in records}), len(records))
        self.assertEqual(sum(r.group == "server" for r in records), 8)
        self.assertEqual(sum(r.group == "security" for r in records), 14)
        self.assertNotIn("nix", {r.package for r in records})

    def test_extensions_append_to_correct_group_and_stage(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/"new.json").write_text(json.dumps({
                "packages": [{
                    "name": "Custom QA command", "candidates": ["cmd-qa"],
                    "category": "integration", "tui_section": "development",
                    "stage": "qa_research", "stage_number": 25,
                }]
            }))
            groups = build_groups({"native": [], "extended": [], "security": []}, root)
            records = records_from_groups(groups)
            self.assertEqual(records[0].group, "development")
            self.assertEqual(records[0].category, "integration")
            self.assertEqual(records[0].stage_number, 25)

    def test_extension_rejects_invalid_package(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/"bad.json").write_text(json.dumps({
                "packages": [{"name": "Unsafe", "candidates": [";bad"],
                              "category": "dev", "tui_section": "development",
                              "stage": "native_packages"}]
            }))
            with self.assertRaises(ValueError):
                load_catalog_extensions(root)

    def test_repo_plan_works_without_installing(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "pacman.conf"
            path.write_text("[core]\n[extra]\n")
            state = plan(["flatpak", "nix", "athena_blackarch"],
                         enabled=True, configure_flatpak=True,
                         nix_scope="multi-user", pacman_config=path,
                         which=lambda name: None)
            self.assertTrue(state["flatpak_configuration"])
            self.assertEqual(state["nix_installation_scope"], "multi-user")
            self.assertFalse(state["applied"])
            self.assertTrue(state["plan_only"])
            self.assertEqual(state["selected_count"], 3)

    def test_repo_options_private_and_validated(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"cfg"/"tui.json"
            item = Settings(repo_setup_enabled=True,
                repo_sources=["chaotic_aur", "flatpak", "nix"],
                configure_flatpak=True, nix_scope="multi-user")
            save_settings(item, path)
            back = read_settings(path)
            self.assertEqual(back.repo_sources, item.repo_sources)
            self.assertEqual(back.nix_scope, "multi-user")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(ValueError):
                validate(["nix", "nix"])
            with self.assertRaises(ValueError):
                validate(["nix"], True, True)


@unittest.skipUnless(HAS_TEXTUAL and ADAPTER.is_file(), "Textual unavailable")
class CuratedTUITests(unittest.IsolatedAsyncioTestCase):
    def make_app(self, settings=None):
        spec = importlib.util.spec_from_file_location("curated_v029_test", ADAPTER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.run_original_classic(
            current(), load(current()), settings or Settings(),
            _test_callback=lambda app: app)

    async def test_seven_visible_catalog_groups_and_console_roles(self):
        app = self.make_app()
        async with app.run_test(size=(124, 43)) as pilot:
            await pilot.pause()
            self.assertEqual(app.menu_labels.count("curated apps"), 1)
            app.switch_section(app.TAB_IDS.index("tab-cli"))
            await pilot.pause()
            self.assertFalse(app.query("#curated-apps-groups"))
            self.assertTrue(app.query_one("#apps-tools-view", Select).display)
            for group, label in GROUPS:
                app._select_app_subcategory(group)
                await pilot.pause()
                self.assertEqual(app.query_one("#tabs").current, "tab-"+group)
                self.assertIn(label, str(app.query_one("#curated-apps-count",Static).render()))
            app.run_command("roles")
            await pilot.pause()
            self.assertTrue(app.query_one("#athena-role-console", Static))
            self.assertFalse(app.query("#athena-roles-install"))

    async def test_repo_toggle_flatpak_nix_and_save(self):
        registrar = Mock()
        registrar.sync.return_value = {}
        saver = Mock(return_value=Path("/virtual/tui.json"))
        with (patch("cmd_toolchain.command_aliases.CommandAliasRegistrar",
                    return_value=registrar),
              patch("cmd_toolchain.tui_model.save_settings", saver)):
            app = self.make_app()
            async with app.run_test(size=(124, 43)) as pilot:
                await pilot.pause()
                gate = app.query_one("#stage-repositories", Checkbox)
                self.assertFalse(gate.value)
                self.assertFalse(app.query_one("#feature-flatpak", Checkbox).display)
                gate.value = True
                await pilot.pause()
                self.assertTrue(app.query_one("#feature-chaotic_aur", Checkbox).display)
                flatpak = app.query_one("#feature-flatpak", Checkbox)
                flatpak.value = True
                await pilot.pause()
                self.assertTrue(app.query_one("#stage-flathub", Checkbox).display)
                self.assertEqual(str(app.query_one("#stage-flathub", Checkbox).label),
                                 "Configure Flatpak")
                app.query_one("#stage-flathub", Checkbox).value = True
                app.query_one("#repo-nix", Checkbox).value = True
                await pilot.pause()
                nix_select=app.query_one("#repo-nix-scope",Select)
                self.assertTrue(nix_select.display)
                nix_select.value = "multi-user"
                await pilot.pause()
                app.action_save()
                await pilot.pause()
                saved = saver.call_args.args[0]
                self.assertTrue(saved.repo_setup_enabled)
                self.assertIn("flatpak", saved.repo_sources)
                self.assertIn("nix", saved.repo_sources)
                self.assertTrue(saved.configure_flatpak)
                self.assertEqual(saved.nix_scope, "multi-user")

    async def test_summary_all_packages_editable_and_searchable(self):
        app = self.make_app()
        async with app.run_test(size=(124, 43)) as pilot:
            await pilot.pause()
            self.assertFalse(app.query("#summary-pkg-native__git"))
            app.switch_section(app.TAB_IDS.index("tab-stages"))
            await pilot.pause()
            app.query_one("#summary-stage-filter", Select).value = "native_packages"
            await pilot.pause()
            mirrors = [x for x in app.query(Checkbox)
                       if x.id and x.id.startswith("summary-pkg-")]
            self.assertEqual(len(mirrors), sum(r.stage == "native_packages" for r in app.catalog_records))
            source = app.query_one("#pkg-native__git", Checkbox)
            mirror = app.query_one("#summary-pkg-native__git", Checkbox)
            mirror.value = True
            await pilot.pause()
            self.assertTrue(source.value)
            source.value = False
            await pilot.pause()
            self.assertFalse(mirror.value)
            summary = app.query_one("#stage-summary-count", Static)
            self.assertIn("curated packages", str(summary.render()))
            app.query_one("#summary-stage-filter", Select).value = "containers"
            await pilot.pause()
            self.assertTrue(app.query("#summary-extra-containers-0"))
            app.query_one("#summary-stage-filter", Select).value = "all"
            await pilot.pause()
            app.query_one("#stage-search",Input).value="postgresql"
            await pilot.pause()
            self.assertTrue(app.query_one("#summary-pkg-native__postgresql",Checkbox).display)
            self.assertFalse(app.query_one("#summary-pkg-native__git",Checkbox).display)


if __name__ == "__main__":
    unittest.main()
