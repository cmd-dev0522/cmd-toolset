"""v0.2.13 regressions: separate engine choices and deferrable addons.

No test calls an actual package manager, Docker, or sudo.
"""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from cmd_toolchain.container_selection import plan_engines, selected_engines
from cmd_toolchain.installation_pipeline import selection_plan, install_selection
from cmd_toolchain.tui_model import Settings, read_settings, save_settings

try:
    from textual.widgets import Checkbox, Select
    TEXTUAL = True
except ImportError:
    TEXTUAL = False

ROOT=Path(__file__).resolve().parents[2]
UI=ROOT/"cmd-toolchain/classic/classic_ui.py"


class EngineModelV0213Tests(unittest.TestCase):
    def test_selection_persistence_and_no_legacy_auto_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"user"/"tui.json"
            source=Settings(container_engines=["docker","podman","kiri"],
                            container_addons=["dockhand"])
            save_settings(source,p)
            restored=read_settings(p)
            self.assertEqual(restored.container_engines,
                             ["docker","podman","kiri"])
            self.assertEqual(restored.container_addons,["dockhand"])
            self.assertEqual(p.stat().st_mode & 0o777,0o600)
            with self.assertRaises(ValueError):
                save_settings(Settings(container_engines=["podman","podman"]),p)
            with self.assertRaises(ValueError):
                save_settings(Settings(container_engines=["fake-engine"]),p)
            self.assertEqual(read_settings(Path(tmp)/"nonexistent").container_engines,[])

    def test_podman_docker_native_and_kiri_deferred(self):
        plan=plan_engines(["podman","docker","kiri"], installed={},
                          which=lambda cmd: None)
        self.assertEqual(plan["selected"],["docker","podman","kiri"])
        self.assertEqual(plan["pacman"],
                         ["docker","docker-compose","docker-buildx",
                          "podman","podman-compose","slirp4netns",
                          "fuse-overlayfs"])
        self.assertIn("kiri",plan["deferred"])
        self.assertNotIn("kiri",plan["pacman"])
        self.assertFalse(plan["mode_is_separate_from_installation"] is False)

    def test_dockhand_deferred_does_not_block_independent_packages(self):
        from cmd_toolchain.addon_install import AddonPlan
        fake=AddonPlan(
            selected=["dockhand","incus"],pacman=["incus"],aur=[],
            compose=False,blocked={"dockhand":"Docker Compose V2 missing"},
            already_installed=[]
        )
        with patch("cmd_toolchain.installation_pipeline.plan_addons",
                   return_value=fake), patch("cmd_toolchain.container_selection.shutil.which", return_value=None):
            out=selection_plan(["git"], ["dockhand","incus"], [],
                               engines=["podman","kiri"], inventory={})
            self.assertTrue(out["can_apply"])
            self.assertEqual(out["ready_addons"],["incus"])
            self.assertIn("dockhand",out["deferred"])
            self.assertIn("kiri",out["deferred"])
            self.assertFalse(out["blockers"])
            self.assertIn("podman",out["packages_not_installed"])

    def test_apply_skips_deferred_dockhand(self):
        from cmd_toolchain.addon_install import AddonPlan
        fake=AddonPlan(selected=["dockhand","incus"],pacman=["incus"],aur=[],
                       compose=False,blocked={"dockhand":"Docker not active"},
                       already_installed=[])
        with (patch("cmd_toolchain.installation_pipeline.plan_addons",
                    return_value=fake),
              patch("cmd_toolchain.installation_pipeline.execute",
                    return_value={"executed":True}) as execute,
              patch("cmd_toolchain.installation_pipeline.execute_addon_plan",
                    return_value={"executed":True}) as addons):
            result=install_selection(["git"], ["dockhand","incus"], [],
                                     engines=[],apply=True,inventory={})
            self.assertTrue(result["executed"])
            addons.assert_called_once_with(["incus"],[])
            execute.assert_called()
        with patch("cmd_toolchain.installation_pipeline.plan_addons",
                   return_value=AddonPlan(
                       selected=["dockhand"],pacman=[],aur=[],compose=False,
                       blocked={"dockhand":"Docker unavailable"},
                       already_installed=[])):
            result=selection_plan([],["dockhand"],[],inventory={})
            self.assertFalse(result["can_apply"])
            self.assertEqual(result["blockers"],[])
            self.assertIn("dockhand",result["deferred"])


@unittest.skipUnless(TEXTUAL and UI.exists(),"Textual missing")
class EngineUIV0213Tests(unittest.IsolatedAsyncioTestCase):
    async def test_independent_checkboxes_and_preview_not_blocked(self):
        from cmd_toolchain.os_detect import current
        from cmd_toolchain.extensions import load
        spec=importlib.util.spec_from_file_location("ui_v0213",UI)
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        app=module.run_original_classic(
            current(),load(current()),
            Settings(container_engines=["podman"],
                     container_addons=["dockhand","incus"]),
            _test_callback=lambda a:a
        )
        with patch("cmd_toolchain.installation_pipeline.install_roles") as install, patch("cmd_toolchain.container_selection.shutil.which", side_effect=lambda name: "/usr/bin/paru" if name=="paru" else None):
            async with app.run_test(size=(135,48)) as pilot:
                await pilot.pause()
                app.switch_section(app.TAB_IDS.index("tab-containers"))
                await pilot.pause()
                self.assertEqual(app.query_one("#stage-containers",Checkbox).label.plain,
                                 "Docker Engine")
                self.assertFalse(app.query_one("#stage-containers",Checkbox).value)
                self.assertTrue(app.query_one("#stage-podman",Checkbox).value)
                self.assertFalse(app.query_one("#stage-kiri",Checkbox).value)
                self.assertEqual(app.selected_engines(),["podman"])
                app.query_one("#stage-kiri",Checkbox).value=True
                await pilot.pause()
                self.assertEqual(app.selected_engines(),["podman","kiri"])
                app.action_install_now()
                await pilot.pause()
                self.assertEqual(app.screen.__class__.__name__,"ConfirmInstall")
                text=", ".join(app.screen.packages)
                self.assertIn("KIRI AUR (interactive PKGBUILD review)",text)
                self.assertIn("kiri-bin",text)
                self.assertIn("dockhand",text)
                self.assertIn("podman",text)
                install.assert_not_called()

    async def test_summary_engine_toggle_stays_independent_of_stage(self):
        from cmd_toolchain.os_detect import current
        from cmd_toolchain.extensions import load
        spec=importlib.util.spec_from_file_location("ui_v0213_summary",UI)
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        app=module.run_original_classic(
            current(),load(current()),Settings(),
            _test_callback=lambda a:a
        )
        async with app.run_test(size=(130,45)) as pilot:
            await pilot.pause()
            app.switch_section(app.TAB_IDS.index("tab-stages"))
            await pilot.pause()
            self.assertFalse(app.query_one("#stage-containers",Checkbox).value)
            app.query_one("#summary-stage-filter",Select).value="containers"
            await pilot.pause()
            docker=app.query_one("#summary-engine-docker",Checkbox)
            podman=app.query_one("#summary-engine-podman",Checkbox)
            kiri=app.query_one("#summary-engine-kiri",Checkbox)
            self.assertFalse(docker.value)
            self.assertFalse(podman.value)
            self.assertFalse(kiri.value)
            podman.value=True
            await pilot.pause()
            self.assertTrue(app.query_one("#stage-podman",Checkbox).value)
            app.query_one("#review-containers",Checkbox).value=True
            await pilot.pause()
            self.assertFalse(app.query_one("#stage-containers",Checkbox).value)
            self.assertEqual(app.selected_engines(),["podman"])


if __name__=="__main__":
    unittest.main()
