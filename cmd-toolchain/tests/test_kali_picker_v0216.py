"""Regression coverage for v0.2.16 Kali Purple TUI paging and synchronization."""
import importlib.util
import unittest
from pathlib import Path

from cmd_toolchain.kali_picker import picker_page, search_tools, PAGE_SIZE
from cmd_toolchain.kali_purple import load_manifest
from cmd_toolchain.tui_model import Settings

ROOT=Path(__file__).resolve().parents[2]
UI=ROOT/"cmd-toolchain/classic/classic_ui.py"

class KaliPickerModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tools=load_manifest()["tools"]

    def test_initial_focus_to_saved_source(self):
        result=picker_page(self.tools, current="python3-dfdatetime",
                           selected={"python3-dfdatetime"},focus_current=True)
        self.assertEqual(result["total"],141)
        self.assertEqual(result["current"],"python3-dfdatetime")
        self.assertLessEqual(len(result["options"]),PAGE_SIZE)
        self.assertGreater(result["page"],0)
        self.assertEqual(len(result["page_options"]),11)

    def test_last_page_has_no_duplicate_or_overflow(self):
        result=picker_page(self.tools,page=200)
        self.assertEqual(result["page"],10)
        self.assertEqual(len(result["options"]),1)
        self.assertNotEqual(result["current"],"__none__")

    def test_categories_and_query(self):
        result=picker_page(self.tools,group="detect")
        self.assertEqual(result["total"],2)
        self.assertEqual(len(result["options"]),2)
        q=picker_page(self.tools,query="velociraptor")
        self.assertEqual(q["total"],1)
        self.assertEqual(q["current"],"velociraptor")

    def test_selected_group_is_read_only_filter(self):
        selected={"python3-dfdatetime","7zip"}
        result=picker_page(self.tools,group="selected",selected=selected)
        self.assertEqual(result["total"],2)
        self.assertEqual({x[1] for x in result["options"]},selected)
        self.assertEqual(selected,{"python3-dfdatetime","7zip"})

    def test_empty_search_and_invalid_args(self):
        result=picker_page(self.tools,query="never-a-real-purple-tool-zxy")
        self.assertEqual(result["current"],None)
        self.assertEqual(result["options"][0][1],"__none__")
        with self.assertRaises(ValueError):
            picker_page(self.tools,group="invalid")
        with self.assertRaises(ValueError):
            picker_page(self.tools,page_size=200)


try:
    from textual.widgets import Checkbox,Input,Select
    TEXTUAL=True
except ImportError:
    TEXTUAL=False

@unittest.skipUnless(TEXTUAL and UI.is_file(),"Textual unavailable")
class KaliPickerUITests(unittest.IsolatedAsyncioTestCase):
    def create(self):
        from cmd_toolchain.os_detect import current
        from cmd_toolchain.extensions import load
        spec=importlib.util.spec_from_file_location("ui_v0216",UI)
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.run_original_classic(
            current(),load(current()),
            Settings(kali_purple_tools=["python3-dfdatetime"]),
            _test_callback=lambda app:app)

    async def test_search_page_select_and_summary_mirrors(self):
        app=self.create()
        async with app.run_test(size=(128,44)) as pilot:
            await pilot.pause()
            app.switch_section(app.TAB_IDS.index("tab-security"))
            await pilot.pause()
            choices=app.query("#kali-list Checkbox")
            self.assertLessEqual(len(choices),15) # includes BLANK
            self.assertIn("Page",str(app.query_one("#kali-page-status").render()))
            app.query_one("#kali-search",Input).value="velociraptor"
            await pilot.pause()
            self.assertEqual(app._kali_row_tools["kali"][0],"velociraptor")
            app.query_one("#kali-row-0",Checkbox).value=True
            await pilot.pause()
            self.assertIn("velociraptor",app._kali_selected)
            app.query_one("#kali-group",Select).value="detect"
            await pilot.pause()
            self.assertTrue(app.query_one("#kali-row-0",Checkbox).disabled)
            self.assertFalse(app._kali_row_tools["kali"])
            app.query_one("#kali-search",Input).value=""
            await pilot.pause()
            self.assertEqual(app._kali_row_tools["kali"][0],"grokevt")
            self.assertFalse(app.query_one("#kali-row-0",Checkbox).disabled)
            app.query_one("#kali-group",Select).value="selected"
            await pilot.pause()
            self.assertEqual(set(app._kali_row_tools["kali"].values()),
                             {"velociraptor","python3-dfdatetime"})
            app.query_one("#kali-group",Select).value="all"
            await pilot.pause()
            app.query_one("#kali-page",Select).value=10
            await pilot.pause()
            self.assertLessEqual(len(choices),15)
            self.assertEqual(app._kali_page,10)
            app.switch_section(app.TAB_IDS.index("tab-stages"))
            await pilot.pause()
            app.query_one("#summary-stage-filter",Select).value="security_packages"
            await pilot.pause()
            await pilot.pause()
            summary=app.query("#summary-kali-list Checkbox")
            self.assertLessEqual(len(summary),15)
            app.query_one("#summary-kali-search",Input).value="arkime"
            await pilot.pause()
            self.assertEqual(app._kali_row_tools["summary-kali"][0],"arkime")
            app.query_one("#summary-kali-row-0",Checkbox).value=True
            await pilot.pause()
            self.assertIn("arkime",app._kali_selected)
            self.assertEqual(app.selected_kali_tools().count("arkime"),1)

if __name__=="__main__":
    unittest.main()
