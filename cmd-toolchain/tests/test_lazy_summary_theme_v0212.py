"""v0.2.12 Summary lazy mounts and theme restyle safeguards."""
from __future__ import annotations

import importlib.util
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from cmd_toolchain.os_detect import current
from cmd_toolchain.extensions import load
from cmd_toolchain.tui_model import Settings
from textual.widgets import Checkbox, Input, Select

UI = Path(__file__).resolve().parents[2]/"cmd-toolchain/classic/classic_ui.py"


class LazySummaryThemeTests(unittest.IsolatedAsyncioTestCase):
    def make_app(self):
        spec=importlib.util.spec_from_file_location("perf_v0212_adapter",UI)
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.run_original_classic(current(),load(current()),Settings(),
                                          _test_callback=lambda app:app)

    async def test_initial_summary_lazy_and_stage_editable(self):
        app=self.make_app()
        async with app.run_test(size=(130,45)) as pilot:
            await pilot.pause()
            begin=time.monotonic()
            app.switch_section(app.TAB_IDS.index("tab-stages"))
            await pilot.pause()
            elapsed=time.monotonic()-begin
            self.assertTrue(app._full_summary_mounted)
            self.assertEqual(app._summary_loaded_stages,set())
            self.assertFalse(app.query("#summary-pkg-native__git"))
            self.assertTrue(app.query("#summary-stage-filter"))
            self.assertTrue(app.query("#summary-general"))
            print("SUMMARY_INITIAL_SECONDS",round(elapsed,4),flush=True)
            app.query_one("#summary-stage-filter",Select).value="native_packages"
            await pilot.pause()
            self.assertIn("native_packages",app._summary_loaded_stages)
            src=app.query_one("#pkg-native__git",Checkbox)
            mirror=app.query_one("#summary-pkg-native__git",Checkbox)
            mirror.value=not src.value
            await pilot.pause()
            self.assertEqual(src.value,mirror.value)
            app.query_one("#summary-stage-filter",Select).value="repositories"
            await pilot.pause()
            self.assertIn("repositories",app._summary_loaded_stages)
            self.assertTrue(app.query("#summary-repo-nix"))

    async def test_bounded_stage_cache_preserves_toggle(self):
        app=self.make_app()
        async with app.run_test(size=(130,45)) as pilot:
            await pilot.pause()
            app.switch_section(app.TAB_IDS.index("tab-stages"))
            await pilot.pause()
            app.query_one("#summary-stage-filter",Select).value="native_packages"
            await pilot.pause()
            git=app.query_one("#summary-pkg-native__git",Checkbox)
            git.value=True
            await pilot.pause()
            for stage in ("extended_apps","security_packages","services","repositories"):
                app.query_one("#summary-stage-filter",Select).value=stage
                await pilot.pause()
            self.assertLessEqual(len(app._summary_loaded_stages),4)
            self.assertNotIn("native_packages",app._summary_loaded_stages)
            app.query_one("#summary-stage-filter",Select).value="native_packages"
            await pilot.pause()
            self.assertTrue(app.query_one("#summary-pkg-native__git",Checkbox).value)

    async def test_theme_preset_skips_redundant_registration(self):
        app=self.make_app()
        async with app.run_test(size=(130,45)) as pilot:
            await pilot.pause()
            app.switch_section(app.TAB_IDS.index("tab-stages"))
            await pilot.pause()
            default=app.theme_choice
            with patch.object(app,"register_theme",wraps=app.register_theme) as register:
                app.choose_theme("nord")
                await pilot.pause()
                self.assertEqual(register.call_count,0)
                app.choose_theme("nord")  # no-op, must not re-register CSS
                self.assertEqual(register.call_count,0)
            self.assertEqual(app.theme_choice,"nord")
            self.assertEqual(app.query_one("#theme-preset",Select).value,"nord")

if __name__=="__main__":
    unittest.main()
