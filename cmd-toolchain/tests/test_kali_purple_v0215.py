"""v0.2.15: Kali Purple catalog, preview, safe source receipts, CLI/TUI."""
from __future__ import annotations
import importlib.util,json,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch

from cmd_toolchain.kali_purple import (
    load_manifest, validate_selection, plan, install, build_python, uninstall,
    source_installed, tool_lookup,
)
from cmd_toolchain.tui_model import Settings,read_settings,save_settings
from cmd_toolchain.installation_pipeline import selection_plan,install_selection

ROOT=Path(__file__).resolve().parents[2]
UI=ROOT/"cmd-toolchain/classic/classic_ui.py"
try:
    from textual.widgets import Checkbox, Select
    TEXTUAL=True
except ImportError:
    TEXTUAL=False


class PurpleCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=load_manifest()
        cls.tools=tool_lookup(cls.doc)

    def test_141_tools_and_exact_groups(self):
        self.assertEqual(len(self.tools),141)
        self.assertEqual(self.doc["repo_priority"],["arch","blackarch","chaotic","nix"])
        self.assertEqual(len([x for x in self.tools.values() if x.get("recipe")]),3)
        self.assertIn("detect",self.tools["grokevt"]["groups"])

    def test_bad_tool_ids_and_injected_recipes_rejected(self):
        for invalid in (["other"],["7zip","7zip"],["../escape"]):
            with self.assertRaises(ValueError):
                validate_selection(invalid,self.doc)
        forged=json.loads(json.dumps(self.doc))
        forged["tools"][0]["recipe"]={
            "kind":"python-venv","reviewed":True,
            "git_url":"https://evil.example/download",
            "commit":"a"*40,"module":"whatever",
        }
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"manifest.json"
            p.write_text(json.dumps(forged))
            with self.assertRaises(ValueError):
                load_manifest(p)

    def test_source_repo_priority_and_deferred(self):
        kw={"doc":self.doc,"installed":{},"repos":set(),
            "which":lambda name:"/usr/bin/"+name}
        p=plan(["7zip","amass","python3-dfdatetime","arkime","thehive"],**kw)
        self.assertEqual([a["provider"] for a in p["actions"]],["arch","source"])
        self.assertIn("amass",p["deferred"])
        self.assertIn("arkime",p["deferred"])
        self.assertIn("thehive",p["deferred"])
        self.assertTrue(p["can_apply"])
        black=plan(["amass"],repos={"blackarch"},doc=self.doc,
                   installed={},which=lambda name:"/usr/bin/"+name)
        self.assertEqual(black["actions"][0]["provider"],"blackarch")
        self.assertEqual(black["actions"][0]["package"],"amass")

    def test_only_deferred_does_not_install(self):
        runner=Mock()
        with tempfile.TemporaryDirectory() as tmp:
            out=install(["malcolm"],doc=self.doc,repos=set(),
                        installed={},run=runner,apply=True,root=Path(tmp),
                        which=lambda _:None)
            self.assertFalse(out["executed"])
            runner.assert_not_called()

    def test_explicit_review_required_to_execute_source(self):
        runner=Mock()
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                install(["python3-dfdatetime"],doc=self.doc,installed={},
                        repos=set(),root=Path(tmp),apply=True,run=runner,
                        which=lambda _:"/usr/bin/test")
            runner.assert_not_called()

    def test_private_build_receipt_uninstall(self):
        tool=self.tools["python3-dfdatetime"]
        with tempfile.TemporaryDirectory() as tmp:
            commands=[]
            def fake_run(argv,*,cwd=None):commands.append(argv)
            with patch("cmd_toolchain.kali_purple.os.geteuid",return_value=1000):
                result=build_python(tool,root=Path(tmp),run=fake_run,
                    verify_commit=lambda path:tool["recipe"]["commit"])
                self.assertTrue(result["installed"])
                self.assertTrue(source_installed(tool,Path(tmp)))
                self.assertEqual(commands[0][:2],["git","init"])
                self.assertTrue(any(x[0]=="git" and "fetch" in x for x in commands))
                self.assertTrue(any("-m" in x and "venv" in x for x in commands))
                self.assertTrue(any("pip" in x for x in commands))
                self.assertFalse(Path(tmp).joinpath("not-managed").exists())
                preview=uninstall(tool["id"],doc=self.doc,root=Path(tmp))
                self.assertFalse(preview["executed"])
                outcome=uninstall(tool["id"],doc=self.doc,root=Path(tmp),apply=True)
                self.assertTrue(outcome["executed"])
                self.assertFalse(source_installed(tool,Path(tmp)))
            with self.assertRaises(RuntimeError):
                uninstall(tool["id"],doc=self.doc,root=Path(tmp),apply=True)

    def test_settings_roundtrip_and_invalid_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"settings.json"
            value=Settings(kali_purple_tools=["7zip","python3-dfdatetime","arkime"])
            save_settings(value,dest)
            self.assertEqual(read_settings(dest).kali_purple_tools,
                             value.kali_purple_tools)
            self.assertEqual(dest.stat().st_mode & 0o777,0o600)
            with self.assertRaises(ValueError):
                save_settings(Settings(kali_purple_tools=["bad-name"]),dest)

    def test_shared_pipeline_does_not_block_other_packages(self):
        with patch("cmd_toolchain.installation_pipeline.plan_addons") as addons:
            from cmd_toolchain.addon_install import AddonPlan
            addons.return_value=AddonPlan(
                selected=["dockhand"],pacman=[],aur=[],compose=False,
                blocked={"dockhand":"Docker Compose not installed"},
                already_installed=[]
            )
            preview=selection_plan(["git"],["dockhand"],[],engines=[],
                     kali_tools=["arkime","7zip","python3-dfdatetime"],
                     allow_source=False,inventory={})
            self.assertIn("kali:arkime",preview["deferred"])
            self.assertIn("kali:python3-dfdatetime",preview["deferred"])
            self.assertTrue(preview["can_apply"])
            self.assertEqual([a["provider"] for a in
                              preview["kali_purple"]["actions"]],["arch"])

    def test_cli_parser_and_confirmation_no_execute(self):
        from cmd_toolchain.cli import main
        with patch("cmd_toolchain.kali_purple.install") as install_mock:
            with self.assertRaises(SystemExit):
                main(["kali","install","7zip","--apply"])
            install_mock.assert_not_called()
            with self.assertRaises(SystemExit):
                main(["install-selected","--apply"])
            install_mock.assert_not_called()


@unittest.skipUnless(TEXTUAL and UI.is_file(),"Textual not available")
class PurpleTUITests(unittest.IsolatedAsyncioTestCase):
    def create(self):
        from cmd_toolchain.os_detect import current
        from cmd_toolchain.extensions import load
        spec=importlib.util.spec_from_file_location("purple_v0215_tui",UI)
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.run_original_classic(
            current(),load(current()),
            Settings(kali_purple_tools=["python3-dfdatetime"]),
            _test_callback=lambda app:app)

    async def test_bounded_rows_not_141_checkboxes_and_summary(self):
        app=self.create()
        async with app.run_test(size=(132,47)) as pilot:
            await pilot.pause()
            app.switch_section(app.TAB_IDS.index("tab-security"))
            await pilot.pause()
            self.assertTrue(app.query("#kali-purple-panel"))
            slot = next(k for k,v in app._kali_row_tools["kali"].items() if v=="python3-dfdatetime")
            self.assertTrue(app.query_one(f"#kali-row-{slot}",Checkbox).value)
            self.assertEqual(len(app.query("#kali-list Checkbox")),14)
            app.query_one("#kali-group",Select).value="recover"
            await pilot.pause()
            self.assertNotIn(app._kali_current,app._kali_selected)
            app.query_one("#kali-row-0",Checkbox).value=True
            await pilot.pause()
            self.assertIn(app._kali_current,app._kali_selected)
            app.switch_section(app.TAB_IDS.index("tab-stages"))
            await pilot.pause()
            app.query_one("#summary-stage-filter",Select).value="security_packages"
            await pilot.pause()
            # Textual mounts newly filtered stage details asynchronously.
            await pilot.pause()
            slot = next(k for k,v in app._kali_row_tools["summary-kali"].items() if v=="python3-dfdatetime")
            self.assertTrue(app.query_one(f"#summary-kali-row-{slot}",Checkbox).value)
            app.query_one("#summary-kali-group",Select).value="recover"
            await pilot.pause()
            self.assertNotIn("python3-dfdatetime", app._kali_row_tools["summary-kali"].values())

    async def test_f5_includes_reviewed_source_and_deferred(self):
        app=self.create()
        async with app.run_test(size=(130,45)) as pilot:
            await pilot.pause()
            app._kali_selected.add("arkime")
            app.action_install_now()
            await pilot.pause()
            self.assertEqual(app.screen.__class__.__name__,"ConfirmInstall")
            items=" ".join(str(x) for x in app.screen.packages)
            self.assertIn("python3-dfdatetime",items)
            self.assertIn("DEFERRED",items)
            self.assertIn("source",items.lower())
            self.assertIn("fb045b1f8a9c",items)

if __name__=="__main__":
    unittest.main()
