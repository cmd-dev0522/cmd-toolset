"""v0.2.18: same individual checkbox style as all existing app controls."""
from __future__ import annotations
import importlib.util
import tempfile
import unittest
from pathlib import Path
from textual.widgets import Checkbox, Input, Select

from cmd_toolchain.kali_picker import picker_page
from cmd_toolchain.kali_purple import load_manifest
from cmd_toolchain.tui_model import Settings,save_settings,read_settings

ROOT=Path(__file__).resolve().parents[2]
UI=ROOT/"cmd-toolchain/classic/classic_ui.py"

class ToggleListDataTests(unittest.TestCase):
    def test_all_tools_reachable_in_bounded_pages(self):
        rows=load_manifest()["tools"]
        actual=[]
        for page in range(11):
            view=picker_page(rows,page=page)
            self.assertLessEqual(len(view["options"]),14)
            actual.extend(item[1] for item in view["options"])
        self.assertEqual(len(actual),141)
        self.assertEqual(set(actual),{item["id"] for item in rows})

    def test_preserves_selected_across_pages_and_settings(self):
        rows=load_manifest()["tools"]
        saved={"7zip","python3-dfdatetime"}
        page=picker_page(rows,selected=saved,current="python3-dfdatetime",
                         focus_current=True)
        self.assertIn("python3-dfdatetime",dict(
            (v,k) for k,v in page["options"]))
        self.assertEqual(saved,{"7zip","python3-dfdatetime"})
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"settings.json"
            save_settings(Settings(kali_purple_tools=sorted(saved)),path)
            self.assertEqual(set(read_settings(path).kali_purple_tools),saved)


class ToggleListTextualTests(unittest.IsolatedAsyncioTestCase):
    def create(self):
        from cmd_toolchain.os_detect import current
        from cmd_toolchain.extensions import load
        spec=importlib.util.spec_from_file_location("ui_v0218",UI)
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.run_original_classic(
            current(),load(current()),
            Settings(kali_purple_tools=["python3-dfdatetime","7zip"]),
            _test_callback=lambda app:app)

    async def test_security_and_summary_independent_switches(self):
        app=self.create()
        async with app.run_test(size=(128,46)) as pilot:
            await pilot.pause()
            app.switch_section(app.TAB_IDS.index("tab-security"))
            await pilot.pause()
            self.assertEqual(len(app.query("#kali-list Checkbox")),14)
            self.assertFalse(app.query("#kali-tool"))
            self.assertFalse(app.query("#kali-toggle"))
            # Same class/visual style as the original package checkbox list.
            from cmdtoolkit.tui.app import NavigationCheckbox
            self.assertIsInstance(app.query_one("#kali-row-0",Checkbox),
                                  NavigationCheckbox)
            self.assertEqual(app._kali_page,6)
            self.assertEqual(len(app._kali_row_tools["kali"]),14)
            slot=next(k for k,v in app._kali_row_tools["kali"].items()
                      if v=="python3-dfdatetime")
            switch=app.query_one("#kali-row-"+str(slot),Checkbox)
            self.assertTrue(switch.value)
            self.assertTrue(switch.has_class("-on"))
            switch.value=False
            await pilot.pause()
            self.assertNotIn("python3-dfdatetime",app._kali_selected)
            # Search and toggle a different tool on; never mutate old row.
            app.query_one("#kali-search",Input).value="velociraptor"
            await pilot.pause()
            self.assertEqual(app._kali_row_tools["kali"][0],"velociraptor")
            app.query_one("#kali-row-0",Checkbox).value=True
            await pilot.pause()
            self.assertIn("velociraptor",app._kali_selected)
            self.assertNotIn("python3-dfdatetime",app._kali_selected)
            app.query_one("#kali-group",Select).value="detect"
            await pilot.pause()
            self.assertFalse(app.query_one("#kali-row-0",Checkbox).display)
            self.assertIn("velociraptor",app._kali_selected)
            app.query_one("#kali-search",Input).value=""
            await pilot.pause()
            self.assertEqual(app._kali_row_tools["kali"][0],"grokevt")
            app.switch_section(app.TAB_IDS.index("tab-stages"))
            await pilot.pause()
            app.query_one("#summary-stage-filter",Select).value="security_packages"
            await pilot.pause()
            await pilot.pause()
            self.assertEqual(len(app.query("#summary-kali-list Checkbox")),14)
            self.assertFalse(app.query("#summary-kali-tool"))
            from cmdtoolkit.tui.app import NavigationCheckbox
            self.assertIsInstance(app.query_one("#summary-kali-row-0",Checkbox),
                                  NavigationCheckbox)
            app.query_one("#summary-kali-search",Input).value="arkime"
            await pilot.pause()
            self.assertEqual(app._kali_row_tools["summary-kali"][0],"arkime")
            app.query_one("#summary-kali-row-0",Checkbox).value=True
            await pilot.pause()
            self.assertIn("arkime",app._kali_selected)
            self.assertEqual(app.selected_kali_tools().count("arkime"),1)
            app.switch_section(app.TAB_IDS.index("tab-security"))
            await pilot.pause()
            app.query_one("#kali-group",Select).value="selected"
            await pilot.pause()
            self.assertIn("arkime",set(app._kali_row_tools["kali"].values()))
            self.assertIn("velociraptor",set(app._kali_row_tools["kali"].values()))

if __name__=="__main__":
    unittest.main()
