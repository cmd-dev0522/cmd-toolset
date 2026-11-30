"""No-sudo preflight regression for unavailable curated pacman entries."""
from __future__ import annotations

import subprocess
import unittest
from unittest.mock import patch

from cmd_toolchain.installation_pipeline import install_selection, selection_plan
from cmd_toolchain.package_inventory import available_sync_packages


INVALID = ["ghost-downloader-bin", "appimagelauncher", "winboat-bin",
           "naps2", "jamovi"]


class RepoAvailabilityTests(unittest.TestCase):
    def test_sync_snapshot_is_read_only_and_parsed(self):
        calls = []

        def run(argv, **kwargs):
            calls.append((argv, kwargs))
            return subprocess.CompletedProcess(argv, 0, "git\nsteam\ngit\n", "")

        result = available_sync_packages(runner=run, which=lambda x: "/usr/bin/pacman")
        self.assertEqual(result, {"git", "steam"})
        self.assertEqual(calls[0][0], ["pacman", "-Slq"])
        self.assertFalse(any("sudo" in s for s in calls[0][0]))

    def test_sync_snapshot_failure_is_unknown(self):
        def failed(argv, **kwargs):
            return subprocess.CompletedProcess(argv, 1, "", "sync db missing")
        self.assertIsNone(available_sync_packages(
            runner=failed, which=lambda x: "/usr/bin/pacman"))

    def test_five_missing_deferred_but_valid_git_kept(self):
        plan = selection_plan(INVALID + ["git"], [], [], inventory={},
                              repository_packages={"git", "steam"})
        self.assertEqual(plan["packages_not_installed"], ["git"])
        self.assertEqual(set(plan["packages_deferred"]),
                         {"pacman:" + name for name in INVALID})
        self.assertTrue(plan["can_apply"])
        self.assertEqual(plan["packages"], INVALID + ["git"])

    def test_all_missing_is_not_runnable(self):
        plan = selection_plan(INVALID, [], [], inventory={},
                              repository_packages={"git"})
        self.assertFalse(plan["can_apply"])
        self.assertFalse(plan["packages_not_installed"])

    def test_installed_foreign_package_is_not_reinstalled(self):
        plan = selection_plan(["ghost-downloader-bin", "git"], [], [],
                              inventory={"ghost-downloader-bin": "1.0"},
                              repository_packages={"git"})
        self.assertEqual(plan["packages_not_installed"], ["git"])
        self.assertFalse(plan["packages_deferred"])
        self.assertIn("ghost-downloader-bin", plan["packages_already_installed"])

    def test_unknown_repo_snapshot_fails_closed(self):
        with patch("cmd_toolchain.installation_pipeline.available_sync_packages",
                   return_value=None):
            plan = selection_plan(["git"], [], [], inventory={})
        self.assertFalse(plan["can_apply"])
        self.assertIn("pacman:git", plan["deferred"])

    def test_execution_only_receives_verified_packages(self):
        with (patch("cmd_toolchain.installation_pipeline.available_sync_packages",
                    return_value={"git"}),
              patch("cmd_toolchain.installation_pipeline.execute",
                    return_value={"executed": True}) as execute):
            result = install_selection(INVALID + ["git"], [], [], inventory={},
                                       apply=True)
        self.assertTrue(result["executed"])
        execute.assert_called_once()
        args = execute.call_args.args[0]
        self.assertEqual(args[-1], "git")
        self.assertTrue(all(name not in args for name in INVALID))


if __name__ == "__main__":
    unittest.main()
