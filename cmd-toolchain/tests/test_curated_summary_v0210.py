"""v0.2.10: actual Textual regression for complete curated apps and Summary.

These tests are safe: they do not apply repositories, packages, daemons or rice.
"""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from cmd_toolchain.catalog_registry import load_records, load_server_records, plan_extra_key
from cmd_toolchain.os_detect import current
from cmd_toolchain.extensions import load
from cmd_toolchain.tui_model import Settings, read_settings, save_settings

try:
    from textual.widgets import Checkbox, Input, OptionList, Select, Static
    HAS_TEXTUAL = True
except ImportError:
    HAS_TEXTUAL = False

ROOT = Path(__file__).resolve().parents[2]
UI = ROOT / "cmd-toolchain/classic/classic_ui.py"


class CuratedModelV0210Tests(unittest.TestCase):
    def test_stable_plan_extras_validation_and_persistence(self):
        self.assertEqual(plan_extra_key("image", "ReDroid Android 16"),
                         "image-redroid-android-16")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "cfg" / "tui.json"
            item = Settings(
                service_features=["pixi", "mise"],
                summary_extras=["image-redroid-android-16",
                                "special-tui-frameworks"],
            )
            save_settings(item, path)
            copy = read_settings(path)
            self.assertEqual(copy.service_features, item.service_features)
            self.assertEqual(copy.summary_extras, item.summary_extras)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(ValueError):
            save_settings(Settings(service_features=["pixi", "pixi"]), path)
        with self.assertRaises(ValueError):
            save_settings(Settings(summary_extras=["../../bad"]), path)

    def test_every_group_and_extra_catalog_available(self):
        rows = load_records(ROOT)
        self.assertGreaterEqual(len(rows), 103)
        self.assertEqual(len({r.package for r in rows}), len(rows))
        server_rows = load_server_records(ROOT)
        self.assertGreater(len(server_rows), 8)
        self.assertEqual(len({r.package for r in server_rows}), len(server_rows))
        self.assertTrue(all(r.group == "server" for r in server_rows))
        self.assertTrue(any(x.group == "server" for x in rows))
        self.assertTrue(any(x.group == "security" for x in rows))
        self.assertNotIn("nix", {r.package for r in rows})


@unittest.skipUnless(HAS_TEXTUAL and UI.is_file(), "Textual unavailable")
class CuratedUIV0210Tests(unittest.IsolatedAsyncioTestCase):
    def create(self, settings=None):
        spec = importlib.util.spec_from_file_location(
            "curated_ui_v0210", UI
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.run_original_classic(
            current(), load(current()), settings or Settings(),
            _test_callback=lambda app: app,
        )

    async def test_curated_navigation_all_six_and_services_editable(self):
        app = self.create()
        async with app.run_test(size=(140, 52)) as pilot:
            await pilot.pause()
            app.switch_section(app.TAB_IDS.index("tab-cli"))
            await pilot.pause()
            groups = app.query_one("#apps-tools-view", Select)
            self.assertTrue(groups.display)
            self.assertEqual(len(app.APP_SUBCATEGORIES), 7)
            self.assertFalse(app.query("#curated-group-list"))
            for i, (label, key) in enumerate(app.APP_SUBCATEGORIES):
                app._select_app_subcategory(key)
                await pilot.pause()
                self.assertEqual(groups.value, key)
                self.assertEqual(app.query_one("#tabs").current, "tab-" + key)
                self.assertGreater(app._curated_group_count(key), 0)
            app._select_app_subcategory("server")
            await pilot.pause()
            self.assertTrue(app.query("#serverpkg-pkg-security__cyber_toolkit"))
            app.switch_section(app.TAB_IDS.index("tab-tools"))
            await pilot.pause()
            self.assertFalse(app.query_one("#feature-nix", Checkbox).display)
            self.assertFalse(app.query_one("#feature-mise", Checkbox).disabled)
            self.assertFalse(app.query_one("#feature-pixi", Checkbox).disabled)
            for stage in ("surrealdb", "herdr", "omniget", "integrations",
                          "services", "post_validate", "post_verify"):
                self.assertFalse(app.query_one(
                    "#stage-" + stage, Checkbox).disabled)

    async def test_repo_nix_and_flatpak_layout(self):
        app = self.create()
        async with app.run_test(size=(140, 52)) as pilot:
            await pilot.pause()
            app.switch_section(app.TAB_IDS.index("tab-repositories"))
            await pilot.pause()
            gate = app.query_one("#stage-repositories", Checkbox)
            self.assertEqual(gate.parent.styles.grid_size_columns, 1)
            self.assertEqual([node.id for node in gate.parent.children],
                ["stage-repositories", "feature-chaotic_aur",
                 "feature-athena", "feature-garuda", "feature-paru",
                 "feature-yay", "feature-flatpak", "stage-flathub", "repo-nix"])
            self.assertIs(app.query_one("#repo-nix").parent, gate.parent)
            self.assertFalse(app.query_one("#feature-flatpak").display)
            gate.value = True
            await pilot.pause()
            self.assertTrue(app.query_one("#feature-flatpak").display)
            self.assertFalse(app.query_one("#stage-flathub").display)
            app.query_one("#feature-flatpak", Checkbox).value = True
            app.query_one("#repo-nix", Checkbox).value = True
            await pilot.pause()
            self.assertTrue(app.query_one("#stage-flathub").display)
            self.assertTrue(app.query_one("#repo-nix-scope").display)
            self.assertFalse(app.query("#repo-nix-block"))

    async def test_summary_stage_group_filter_and_bidirectional_edit(self):
        app = self.create()
        async with app.run_test(size=(140, 52)) as pilot:
            await pilot.pause()
            app.switch_section(app.TAB_IDS.index("tab-stages"))
            await pilot.pause()
            self.assertTrue(app.query("#summary-general"))
            self.assertTrue(app.query("#summary-stage-filter"))
            self.assertTrue(app.query("#summary-group-filter"))
            self.assertEqual(len(app._summary_pkg_mirrors), 0)
            app.query_one("#summary-stage-filter", Select).value = "native_packages"
            await pilot.pause()
            app.query_one("#summary-stage-filter", Select).value = "services"
            app.query_one("#summary-group-filter", Select).value = "server"
            await pilot.pause()
            self.assertTrue(app.query_one(
                "#summary-pkg-native__postgresql", Checkbox).display)
            self.assertFalse(app.query_one(
                "#summary-pkg-native__git", Checkbox).display)
            app.query_one("#summary-stage-filter", Select).value = "integrations"
            app.query_one("#summary-group-filter", Select).value = "all"
            await pilot.pause()
            original = app.query_one("#feature-pixi", Checkbox)
            mirror = app.query_one("#summary-feature-pixi", Checkbox)
            mirror.value = True
            await pilot.pause()
            self.assertTrue(original.value)
            original.value = False
            await pilot.pause()
            self.assertFalse(mirror.value)
            stage = app.query_one("#review-services", Checkbox)
            app.query_one("#stage-services", Checkbox).value = True
            await pilot.pause()
            self.assertTrue(stage.value)
            app.query_one("#summary-select-profile", Select).value = "server"
            await pilot.pause()
            self.assertEqual(app.query_one("#profile", Select).value, "server")
            app.query_one("#summary-input-prefix", Input).value = "demo"
            await pilot.pause()
            self.assertEqual(app.query_one("#prefix", Input).value, "demo")

    async def test_external_image_toggles_persist_without_installing(self):
        registrar = Mock()
        registrar.sync.return_value = {}
        saver = Mock(return_value=Path("/virtual/tui.json"))
        with (patch("cmd_toolchain.command_aliases.CommandAliasRegistrar",
                    return_value=registrar),
              patch("cmd_toolchain.tui_model.save_settings", saver)):
            app = self.create()
            async with app.run_test(size=(140, 52)) as pilot:
                await pilot.pause()
                self.assertTrue(app._plan_only_catalog_ids)
                native_id, key = next(iter(app._plan_only_catalog_ids.items()))
                app.query_one("#" + native_id, Checkbox).value = True
                app.switch_section(app.TAB_IDS.index("tab-stages"))
                await pilot.pause()
                stage = next(stage for stage, notes in app._summary_stage_notes.items() if any(token == key for _, _, token in notes))
                app.query_one("#summary-stage-filter", Select).value = stage
                await pilot.pause()
                mirrors = [wid for wid, token in
                           app._summary_special_controls.items() if token == key]
                self.assertEqual(len(mirrors), 1)
                box = app.query_one("#" + mirrors[0], Checkbox)
                self.assertTrue(box.value)
                box.value = False
                await pilot.pause()
                self.assertFalse(app.query_one("#" + native_id, Checkbox).value)
                box.value = True
                await pilot.pause()
                app.action_save()
                await pilot.pause()
                saved = saver.call_args.args[0]
                self.assertIn(key, saved.summary_extras)
                self.assertNotIn(key, saved.selected)
                self.assertEqual(len(saved.stage_selections), 24)


if __name__ == "__main__":
    unittest.main()
