"""v0.2.11 security and CLI/TUI integration tests. Never execute sudo.

All tests mock downloads, pacman, key import, repository files, and roles.
"""
from __future__ import annotations
import importlib.util
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from cmd_toolchain.athena_provision import (
    ATHENA_FINGERPRINT, ATHENA_KEY, ATHENA_SECTION,
    apply_athena_roles, install_repositories, prepare_bootstrap,
    validate_athena_mirrors, verify_athena_fingerprint,
    verify_blackarch,
)
from cmd_toolchain.cyber_roles import install_roles, plan_roles
from cmd_toolchain.installation_pipeline import install_selection, selection_plan
from cmd_toolchain.tui_model import Settings
from cmd_toolchain.os_detect import current
from cmd_toolchain.extensions import load

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "cmd-toolchain/classic/classic_ui.py"
try:
    from textual.widgets import Checkbox, Select
    HAS_TEXTUAL = True
except ImportError:
    HAS_TEXTUAL = False


class AthenaProvisionTests(unittest.TestCase):
    def test_mirrorlist_rejects_insecure_and_config_injection(self):
        good = validate_athena_mirrors(
            b"# Athena mirror\nServer = https://hub.athenaos.org/$repo/$arch\n")
        self.assertIn(b"https://hub", good)
        for payload in (
            b"Server = http://insecure.test/$repo/$arch\n",
            b"Server = https://okay.test/$repo\n[evil]\n",
            b"Server = https://okay.test/$repo\nX = evil\n",
        ):
            with self.assertRaises(ValueError):
                validate_athena_mirrors(payload)

    def test_key_requires_full_published_fingerprint(self):
        verify_athena_fingerprint(
            "pub rsa4096\nKey fingerprint = " +
            " ".join(ATHENA_FINGERPRINT[i:i+4]
                     for i in range(0, 40, 4)))
        with self.assertRaises(RuntimeError):
            verify_athena_fingerprint("Key fingerprint = " + ATHENA_KEY)

    def test_blackarch_digest_fails_closed(self):
        with self.assertRaises(RuntimeError):
            verify_blackarch(b"#!/bin/bash\necho changed\n")

    def test_plan_never_downloads_or_runs_root_commands(self):
        with (patch("cmd_toolchain.cyber_roles.configured_repo_names", return_value=["core", "extra"]),
              patch("cmd_toolchain.cyber_roles.plan_roles", side_effect=lambda names: plan_roles(names, which=lambda name: None if name == "cyber-toolkit" else "/usr/bin/" + name)),
              patch("cmd_toolchain.athena_provision.fetch_verified") as fetch,
              patch("cmd_toolchain.athena_provision.subprocess.run") as runner):
            preview = install_roles(["web", "blue"], apply=False)
            self.assertFalse(preview["executed"])
            self.assertTrue(preview["automatically_enables_repositories"])
            self.assertTrue(preview["can_apply"])
            self.assertTrue(preview["prerequisites"]["install_cyber_toolkit"])
            fetch.assert_not_called()
            runner.assert_not_called()

    def test_preflight_downloads_all_before_installing(self):
        with patch("cmd_toolchain.athena_provision.verify_blackarch",
                   return_value="abc123"):
            fetched = {
                "https://blackarch.org/strap.sh": b"#!/bin/bash\necho mock\n",
            }
            from cmd_toolchain.athena_provision import ATHENA_MIRRORLIST
            fetched[ATHENA_MIRRORLIST] = (
                b"Server = https://hub.athenaos.org/$repo/$arch\n"
            )
            data = prepare_bootstrap(
                {"athena", "blackarch"},
                fetch=lambda url: fetched[url])
        self.assertIn("athena", data)
        self.assertIn("blackarch", data)
        self.assertEqual(data["blackarch_sha256"], "abc123")

    def test_repo_bootstrap_order_is_shared_without_actual_root(self):
        calls = []
        def fake_run(argv, *, input=None, capture=False):
            calls.append((list(argv), input))
            if capture:
                return SimpleNamespace(stdout="Key fingerprint = " + ATHENA_FINGERPRINT)
            return SimpleNamespace(returncode=0)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "pacman.conf"
            path.write_text("[core]\n[extra]\n")
            # Only prerecorded bytes, injected fake shell runner; no sudo calls.
            output = install_repositories(
                existing={"core", "extra"},
                prepared={
                    "athena": b"Server = https://hub.athenaos.org/$repo/$arch\n",
                    "blackarch": b"#!/bin/bash\nexit 0\n",
                    "blackarch_sha256": "dummy",
                },
                run=fake_run,
                conf=path,
            )
        self.assertEqual(output["added"], ["athena", "blackarch"])
        names = [line[0] for line in calls]
        self.assertIn(["sudo", "pacman-key", "--recv-keys", ATHENA_KEY,
                       "--keyserver", "keys.openpgp.org"], names)
        self.assertIn(["sudo", "tee", "-a", str(path)], names)
        self.assertEqual(names[-1][:2], ["sudo", "/bin/bash"])
        self.assertIn(ATHENA_SECTION, [entry[1] for entry in calls])

    def test_full_install_calls_repo_then_upgrade_then_roles(self):
        events = []
        def fake_runner(argv, **kwargs):
            events.append(("run", argv))
        with (patch("cmd_toolchain.athena_provision.prepare_bootstrap",
                    return_value={"athena": b"mirror",
                                  "blackarch": b"script"}) as bootstrap,
              patch("cmd_toolchain.athena_provision.install_repositories",
                    return_value={"added": ["athena", "blackarch"]}) as repos):
            output = apply_athena_roles(
                ["blue", "web"], existing={"core"},
                which=lambda x: "/usr/bin/" + x,
                run=fake_runner,
            )
        bootstrap.assert_called_once()
        repos.assert_called_once()
        self.assertEqual(events, [
            ("run", ["sudo", "pacman", "-Syu", "--needed", "cyber-toolkit"]),
            ("run", ["sudo", "cyber-toolkit", "blue"]),
            ("run", ["sudo", "cyber-toolkit", "web"]),
        ])
        self.assertTrue(output["executed"])

    def test_cli_and_tui_selection_pipeline_same_backend(self):
        roles = Mock(return_value={"executed": True})
        with (patch("cmd_toolchain.installation_pipeline.install_roles", roles),
              patch("cmd_toolchain.installation_pipeline.execute") as execute):
            run = install_selection([], [], ["blue"], apply=True, inventory={})
            self.assertTrue(run["executed"])
            roles.assert_called_once_with(["blue"], apply=True)
            execute.assert_not_called()

    def test_cli_selection_preview_is_read_only_with_many_packages(self):
        packages = ["candidate%03d" % i for i in range(83)]
        with patch("cmd_toolchain.installation_pipeline.install_roles") as roles:
            # Synthetic package names are explicitly supplied as a mock repo;
            # production previews check enabled pacman sync databases instead.
            preview = selection_plan(packages, [], [], inventory={},
                                     repository_packages=packages)
            self.assertEqual(preview["packages_not_installed"], packages)
            self.assertEqual(len(preview["packages"]), 83)
            self.assertFalse(preview["executed"])
            roles.assert_not_called()


@unittest.skipUnless(HAS_TEXTUAL, "Textual unavailable")
class LayoutAndF5Tests(unittest.IsolatedAsyncioTestCase):
    def make_app(self, settings):
        spec = importlib.util.spec_from_file_location("v0211_ui", ADAPTER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.run_original_classic(
            current(), load(current()), settings, _test_callback=lambda app: app)

    async def test_nix_aligned_and_single_group_selector(self):
        app = self.make_app(Settings(
            repo_setup_enabled=True, repo_sources=["nix", "flatpak"],
            nix_scope="multi-user"))
        async with app.run_test(size=(126, 43)) as pilot:
            await pilot.pause()
            app.switch_section(app.TAB_IDS.index("tab-repositories"))
            await pilot.pause()
            nix = app.query_one("#repo-nix", Checkbox)
            flatpak = app.query_one("#feature-flatpak", Checkbox)
            self.assertIs(nix.parent, flatpak.parent)
            self.assertEqual(nix.region.x, flatpak.region.x)
            scope = app.query_one("#repo-nix-scope", Select)
            self.assertTrue(scope.display)
            self.assertFalse(app.query("#repo-nix-block"))
            app.switch_section(app.TAB_IDS.index("tab-cli"))
            await pilot.pause()
            self.assertFalse(app.query("#curated-group-list"))
            self.assertEqual(len(app.APP_SUBCATEGORIES), 7)
            selector = app.query_one("#apps-tools-view", Select)
            self.assertTrue(selector.display)
            selector.value = "media"
            await pilot.pause()
            self.assertEqual(app.query_one("#tabs").current, "tab-media")

    async def test_f5_roles_preview_shows_full_upgrade_without_execution(self):
        app = self.make_app(Settings(athena_roles=["blue"]))
        with (patch("cmd_toolchain.cyber_roles.configured_repo_names", return_value=["core", "extra"]),
              patch("cmd_toolchain.athena_provision.apply_athena_roles") as apply):
            async with app.run_test(size=(126, 43)) as pilot:
                await pilot.pause()
                app.action_install_now()
                await pilot.pause()
                self.assertEqual(app.screen.__class__.__name__, "ConfirmInstall")
                self.assertIn("FULL SYSTEM UPGRADE", ",".join(
                    app.screen.packages))
                apply.assert_not_called()


if __name__ == "__main__":
    unittest.main()
