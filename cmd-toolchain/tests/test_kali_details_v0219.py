"""Regression coverage for Kali Purple group/page labels and installation detail."""
from __future__ import annotations
import importlib.util
import unittest
from pathlib import Path

from cmd_toolchain.kali_display import format_tool, category_heading
from cmd_toolchain.kali_picker import picker_page
from cmd_toolchain.kali_purple import load_manifest, tool_lookup
from cmd_toolchain.tui_model import Settings

ROOT=Path(__file__).resolve().parents[2]
UI=ROOT/"cmd-toolchain/classic/classic_ui.py"

class KaliDetailsModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tools=load_manifest()["tools"]
        cls.by_id=tool_lookup(load_manifest())

    def test_all_141_tools_have_short_descriptions(self):
        self.assertEqual(len(self.tools),141)
        for row in self.tools:
            self.assertGreater(len(row["short_description"]),8,row["id"])
            self.assertLess(len(row["short_description"]),85,row["id"])
            self.assertTrue(row["description_source"],row["id"])

    def test_respond_filter_is_one_page(self):
        page=picker_page(self.tools,group="respond",page=10)
        self.assertEqual(page["total"],6)
        self.assertEqual(page["pages"],1)
        self.assertEqual(page["page"],0)
        self.assertEqual(page["page_options"],[("Page 1 / 1",0)])
        self.assertIn("Respond",category_heading("respond"))

    def test_native_packages_have_installed_versions(self):
        display=format_tool(self.by_id["guymager"],{"guymager":"1.2.3"},
                            repos={"blackarch"},nix_available=True)
        self.assertTrue(display.installed)
        self.assertFalse(display.deferred)
        self.assertIn("✓ INSTALLED 1.2.3",display.label)
        self.assertIn("BlackArch: guymager",display.label)

    def test_repo_not_enabled_is_deferred(self):
        display=format_tool(self.by_id["guymager"],{},repos=set(),
                            nix_available=False)
        self.assertFalse(display.installed)
        self.assertTrue(display.deferred)
        self.assertIn("○ NOT INSTALLED",display.label)
        self.assertIn("DEFERRED",display.label)

    def test_nix_status_not_guessed(self):
        available=format_tool(self.by_id["ghidra"],{},repos=set(),nix_available=True)
        self.assertFalse(available.deferred)
        self.assertIn("NIX STATUS UNKNOWN",available.label)
        missing=format_tool(self.by_id["ghidra"],{},repos=set(),nix_available=False)
        self.assertTrue(missing.deferred)

    def test_source_and_review_disambiguated(self):
        ready=format_tool(self.by_id["python3-dfdatetime"],{},repos=set())
        self.assertIn("Pinned Python source",ready.label)
        self.assertIn("Pinned commit:",ready.tooltip)
        installed=format_tool(self.by_id["python3-dfdatetime"],{},
                              source_receipt=True)
        self.assertTrue(installed.installed)
        unreviewed=format_tool(self.by_id["impacket-scripts"],{})
        self.assertIn("Alias review",unreviewed.label)
        self.assertIn("DEFERRED",unreviewed.label)

    def test_each_rendered_label_has_meaningful_purpose_and_method(self):
        for row in self.tools:
            display=format_tool(row,{},repos=set(),nix_available=False)
            self.assertIn(row["name"]+" — ",display.label)
            self.assertIn("(",display.label)
            self.assertTrue(display.tooltip)
            self.assertTrue(display.method)
            self.assertIn("Install method:",display.tooltip)


class KaliDetailsTextualTests(unittest.IsolatedAsyncioTestCase):
    def create(self):
        from cmd_toolchain.os_detect import current
        from cmd_toolchain.extensions import load
        spec=importlib.util.spec_from_file_location("ui_v0219",UI)
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.run_original_classic(
            current(),load(current()),
            Settings(kali_purple_tools=["python3-dfdatetime"]),
            _test_callback=lambda app:app)

    async def test_respond_heading_page_prompt_and_details_in_two_views(self):
        from textual.widgets import Select, Static, Checkbox
        app=self.create()
        async with app.run_test(size=(140,48)) as pilot:
            await pilot.pause()
            app.switch_section(app.TAB_IDS.index("tab-security"))
            await pilot.pause()
            group=app.query_one("#kali-group",Select)
            group.value="respond"
            await pilot.pause()
            await pilot.pause()
            head=str(app.query_one("#kali-heading",Static).render())
            prompt=str(app.query_one(
                "#kali-page",Select).query_one("SelectCurrent").label)
            self.assertIn("Respond",head)
            self.assertIn("6 matching",head)
            self.assertEqual(prompt,"Page 1 / 1")
            self.assertEqual(app._kali_page,0)
            self.assertEqual(len(app._kali_row_tools["kali"]),6)
            row=app.query_one("#kali-row-0",Checkbox)
            self.assertIn(" — ",str(row.label))
            self.assertIn("NOT INSTALLED",str(row.label))
            self.assertIn("Install method:",str(row.tooltip))

            app.switch_section(app.TAB_IDS.index("tab-stages"))
            await pilot.pause()
            app.query_one("#summary-stage-filter",Select).value="security_packages"
            await pilot.pause()
            await pilot.pause()
            summary=app.query_one("#summary-kali-group",Select)
            summary.value="respond"
            await pilot.pause()
            await pilot.pause()
            head=str(app.query_one("#summary-kali-heading",Static).render())
            prompt=str(app.query_one(
                "#summary-kali-page",Select).query_one("SelectCurrent").label)
            self.assertIn("Respond",head)
            self.assertIn("6 matching",head)
            self.assertEqual(prompt,"Page 1 / 1")
            self.assertEqual(len(app._kali_row_tools["summary-kali"]),6)
            self.assertEqual(app.selected_kali_tools(),["python3-dfdatetime"])


if __name__=="__main__":
    unittest.main()
