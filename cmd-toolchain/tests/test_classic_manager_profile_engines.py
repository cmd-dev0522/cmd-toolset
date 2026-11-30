"""Original Textual Manager, profiles and container modes regression tests."""
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
sys.path.insert(0, str(ROOT))
from cmd_toolchain.tui_model import Settings, read_settings, save_settings
from cmd_toolchain.os_detect import current
from cmd_toolchain.extensions import load

try:
    from textual.widgets import Select, Checkbox, Static
except ModuleNotFoundError as exc:
    if exc.name not in ("textual", "rich"):
        raise
    HAS_TEXTUAL = False
else:
    HAS_TEXTUAL = True

ADAPTER = WORKSPACE / "cmd-toolchain/classic/classic_ui.py"
LEGACY = WORKSPACE / "cmd-toolchain/vendor/cmd-cachy-legacy"


class ProfilePersistence(unittest.TestCase):
    def test_new_fields_saved_and_backwards_compatible(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "config" / "tui.json"
            old = {
                "version": 1, "prefix": "yaya", "theme": "graphite",
                "selected": ["mise"], "display_alias": "denia"
            }
            path.parent.mkdir()
            path.write_text(json.dumps(old))
            state = read_settings(path)
            self.assertEqual(state.profile, "desktop")
            self.assertEqual(state.desktop_components, [])
            state.profile = "custom"
            state.display_mode = "x11"
            state.desktop_components = ["cosmic"]
            state.server_components = ["lxqt"]
            save_settings(state, path)
            saved = read_settings(path)
            self.assertEqual(saved.prefix, "yaya")
            self.assertEqual(saved.display_alias, "denia")
            self.assertEqual(saved.selected, ["mise"])
            self.assertEqual(saved.profile, "custom")
            self.assertEqual(saved.display_mode, "x11")
            self.assertEqual(saved.desktop_components, ["cosmic"])
            self.assertEqual(saved.server_components, ["lxqt"])
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_invalid_profile_and_component_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "tui.json"
            for value in (
                Settings(profile="../root"),
                Settings(display_mode="kde"),
                Settings(desktop_components=["../hyprland"]),
                Settings(server_components=["sudo"]),
            ):
                with self.subTest(value=value):
                    with self.assertRaises(ValueError):
                        save_settings(value, path)
            self.assertFalse(path.exists())


@unittest.skipUnless(HAS_TEXTUAL and ADAPTER.exists() and LEGACY.exists(),
                     "Original optional Textual UI missing")
class ClassicManagerAndEngineTests(unittest.IsolatedAsyncioTestCase):
    def build_app(self, prefs=None):
        spec = importlib.util.spec_from_file_location("cmd_profile_engine_classic", ADAPTER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.run_original_classic(
            current(), load(current()), prefs or Settings(),
            _test_callback=lambda app: app
        )

    async def test_mise_visible_in_manager_and_four_modes(self):
        app = self.build_app()
        async with app.run_test(size=(120, 43)) as pilot:
            manager_entries = app.package_groups["cli"]["manager"]
            self.assertEqual(
                [entry["name"] for section, entry in manager_entries
                 if entry["name"].lower() == "mise"], ["mise"]
            )
            self.assertNotIn(
                "mise",
                [entry["name"].lower() for section, entries
                 in app.package_groups["development"].items() for section, entry in entries]
            )
            engine = app.query_one("#container-mode", Select)
            self.assertFalse(engine.disabled)
            self.assertEqual(
                {name for label, name in app.ENGINE_OPTIONS},
                {"kiri+docker+podman", "kiri+docker==podman", "kiri+podman",
                 "kiri==docker+podman"},
            )
            status = str(app.query_one("#engine-health", Static).render())
            self.assertIn("KIRI", status)
            self.assertIn("experimental", status)
            self.assertIn("not automatically installed", status)
            engine.value = "kiri+podman"
            await pilot.pause()
            self.assertEqual(engine.value, "kiri+podman")
            # Selecting an engine must not persist any change until Save.
            self.assertEqual(app.saved_engine_result["saved"], False)

    async def test_profile_edit_saves_plan_and_stages_engine_without_install(self):
        alias_manager = Mock()
        alias_manager.sync.return_value = {"yaya-toolset": "cmd-toolset"}
        saver = Mock(return_value=Path("/virtual/user-settings.json"))
        engine_writer = Mock(return_value={
            "mode": "kiri==docker+podman", "saved": True,
            "applied_to_services": False,
        })
        # Build the adapter while core imports are mocked: no user or system
        # file is actually changed by this test.
        with (
            patch("cmd_toolchain.command_aliases.CommandAliasRegistrar", return_value=alias_manager),
            patch("cmd_toolchain.tui_model.save_settings", saver),
            patch("cmd_toolchain.container_engines.write_config", engine_writer),
            patch("cmd_toolchain.container_engines.read_config", return_value={"mode": "kiri+docker+podman"}),
        ):
            app = self.build_app(Settings(prefix="yaya", display_alias="denia"))
            async with app.run_test(size=(120, 43)) as pilot:
                profile = app.query_one("#profile", Select)
                self.assertFalse(profile.disabled)
                profile.value = "custom"
                await pilot.pause()
                self.assertFalse(app.query_one("#desktop-cosmic", Checkbox).disabled)
                # X11 server sessions are intentionally hidden/disabled until
                # the server display mode is explicitly set to X11.
                self.assertTrue(app.query_one("#plan-server-lxqt", Checkbox).disabled)
                app.query_one("#display-mode", Select).value = "x11"
                await pilot.pause()
                self.assertFalse(app.query_one("#plan-server-lxqt", Checkbox).disabled)
                app.query_one("#desktop-cosmic", Checkbox).value = True
                app.query_one("#plan-server-lxqt", Checkbox).value = True
                app.query_one("#container-mode", Select).value = "kiri==docker+podman"
                await pilot.pause()
                app.action_save()
                await pilot.pause()
                saved = saver.call_args.args[0]
                self.assertEqual(saved.profile, "custom")
                self.assertEqual(saved.display_mode, "x11")
                self.assertIn("cosmic", saved.desktop_components)
                self.assertIn("lxqt", saved.server_components)
                self.assertEqual(saved.prefix, "yaya")
                self.assertEqual(saved.display_alias, "denia")
                engine_writer.assert_called_once_with("kiri==docker+podman")
                alias_manager.sync.assert_called_once()
                self.assertFalse(app.saved_engine_result["applied_to_services"])
                self.assertIn("not applied", str(app.query_one("#status", Static).render()))

if __name__ == "__main__":
    unittest.main()
