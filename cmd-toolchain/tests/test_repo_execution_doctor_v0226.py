"""Repository execution and post-install doctor regressions (no root actions)."""
# -*- coding: utf-8 -*-
from __future__ import annotations
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cmd_toolchain.repository_runtime import action_plan
from cmd_toolchain.installation_pipeline import selection_plan, install_selection
from cmd_toolchain.post_install_doctor import report


class RepoExecutionTests(unittest.TestCase):
    def test_previews_selected_repos_without_mutating_system(self):
        p=action_plan(["chaotic_aur","garuda","athena_blackarch","flatpak","nix"],
                      enabled=True,configure_flatpak=True,nix_scope="multi-user",
                      repo_sections={"core","extra"},which=lambda x: None,
                      profile=__import__("cmd_toolchain.os_detect", fromlist=["detect"]).detect({"ID":"cachyos"}),
                      extension=__import__("types").SimpleNamespace(EXTENSION_ID="cachyos"))
        self.assertEqual([a["id"] for a in p["actions"]],
                         ["chaotic_aur","garuda","athena_blackarch",
                          "nix_daemon","flathub"])
        self.assertEqual(p["native_packages"],["flatpak","nix"])
        self.assertTrue(p["requires_full_upgrade"])

    def test_ready_flathub_and_nix_daemon_are_not_reoffered(self):
        from subprocess import CompletedProcess
        def runner(argv, **kw):
            output = ("flathub\n" if argv[0] == "flatpak" else "active\n")
            return CompletedProcess(argv, 0, output, "")
        p=action_plan(["nix", "flatpak"], enabled=True,
                      configure_flatpak=True, nix_scope="multi-user",
                      repo_sections={"core"}, which=lambda x: "/usr/bin/" + x,
                      runner=runner)
        self.assertEqual(p["actions"],[])
        self.assertEqual(p["native_packages"],[])

    def test_disabled_repos_never_queue_actions(self):
        p=action_plan(["chaotic_aur","garuda"], enabled=False,
                      repo_sections={"core"})
        self.assertEqual(p["actions"],[])
        self.assertFalse(p["requires_full_upgrade"])

    def test_preview_exposes_full_upgrade_and_never_executes(self):
        with (patch("cmd_toolchain.installation_pipeline.apply_repository_actions") as apply,
              patch("cmd_toolchain.repository_runtime.pacman_sections", return_value=("core", "extra")),
              patch("cmd_toolchain.repository_runtime.shutil.which", return_value=None),
              patch("cmd_toolchain.installation_pipeline.plan_repository_actions", return_value=action_plan(["chaotic_aur","nix"], enabled=True, nix_scope="multi-user", repo_sections={"core"}, which=lambda x: None))):
            p=selection_plan([],[],[],inventory={},repository_packages={"nix"},
                             repo_setup_enabled=True,repo_sources=["chaotic_aur","nix"],
                             nix_scope="multi-user")
        self.assertTrue(p["can_apply"])
        self.assertTrue(p["install_order"][0].startswith("explicitly confirmed"))
        self.assertIn("nix",p["packages_not_installed"])
        apply.assert_not_called()

    def test_order_repos_upgrade_native_post(self):
        events=[]
        repo={"enabled":True,"actions":[{"id":"chaotic_aur","label":"Chaotic"}],
              "deferred":{},"native_packages":[],
              "requires_full_upgrade":True}
        def apply_repo(*a,**kw):
            events.append("repo")
            return {"executed":True}
        def execute(command,*,apply):
            events.append("upgrade" if command[-1]=="-Syu" else "packages")
            return {"executed":True}
        def after(*args,**kwargs):
            events.append("post")
            return []
        with (patch("cmd_toolchain.installation_pipeline.plan_repository_actions",return_value=repo),
              patch("cmd_toolchain.installation_pipeline.apply_repository_actions",side_effect=apply_repo),
              patch("cmd_toolchain.installation_pipeline.apply_post_packages",side_effect=after),
              patch("cmd_toolchain.installation_pipeline.execute",side_effect=execute),
              patch("cmd_toolchain.installation_pipeline.installed_packages",return_value={}),
              patch("cmd_toolchain.installation_pipeline.available_sync_packages",return_value={"git"})):
            result=install_selection(["git"],[],[],inventory={},
                                     repo_setup_enabled=True,repo_sources=["chaotic_aur"],
                                     apply=True)
        self.assertTrue(result["executed"])
        self.assertEqual(events,["repo","upgrade","packages","post"])

    def test_existing_repos_do_not_require_upgrade(self):
        p=action_plan(["chaotic_aur","garuda","athena_blackarch"], enabled=True,
                      repo_sections={"chaotic-aur","garuda","athena","blackarch"})
        self.assertEqual(p["actions"],[])
        self.assertFalse(p["requires_full_upgrade"])

    def test_cli_repository_apply_must_be_confirmed(self):
        from cmd_toolchain.cli import main
        with patch("cmd_toolchain.installation_pipeline.install_selection") as run:
            with self.assertRaises(SystemExit):
                main(["repo-setup","apply"])
        run.assert_not_called()


class PostDoctorTests(unittest.TestCase):
    def test_missing_repos_and_packages_detected(self):
        with tempfile.TemporaryDirectory() as td:
            conf=Path(td)/"pacman.conf"
            conf.write_text("[core]\n[extra]\n",encoding="utf-8")
            result=report(selected_packages=["git","nix"],inventory={"git":"2"},
                          repository_enabled=True,
                          repository_sources=["chaotic_aur","nix"],
                          nix_scope="multi-user",conf=conf,which=lambda x: None)
        self.assertFalse(result["all_pass"])
        self.assertGreaterEqual(result["missing"],3)
        self.assertEqual(result["checks"][0]["status"],"MISSING")

    def test_safe_garuda_search_policy(self):
        with tempfile.TemporaryDirectory() as td:
            conf=Path(td)/"pacman.conf"
            conf.write_text("[core]\n[garuda]\nUsage = Sync Search\n",
                            encoding="utf-8")
            p=report(inventory={},conf=conf,repository_enabled=True,
                     repository_sources=["garuda"])
            self.assertTrue(p["all_pass"])


if __name__=="__main__":
    unittest.main()
