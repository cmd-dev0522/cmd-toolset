"""Read-only Kiri service and group-access diagnostics."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from cmd_toolchain.container_engines import kiri_access_plan


class KiriAccessRecoveryTests(unittest.TestCase):
    def check_plan(self, *, account=False, session=False, reason="socket-not-present",
                   installed=True, service_active=False):
        with (
            patch("cmd_toolchain.container_engines.pwd.getpwuid",
                  return_value=SimpleNamespace(pw_name="cmd")),
            patch("cmd_toolchain.container_engines.grp.getgrnam",
                  return_value=SimpleNamespace(gr_gid=938)),
            patch("cmd_toolchain.container_engines.os.getgrouplist",
                  return_value=[1001, 938] if account else [1001]),
            patch("cmd_toolchain.container_engines.os.getgroups",
                  return_value=[1001, 938] if session else [1001]),
            patch("cmd_toolchain.container_engines.os.getgid", return_value=1001),
            patch("cmd_toolchain.container_engines.os.getegid", return_value=1001),
        ):
            return kiri_access_plan(
                probe=lambda _: {"ready": reason == "docker-api-ping-ok", "reason": reason},
                which=lambda _: "/usr/bin/kiri" if installed else None,
                service_active=service_active,
            )

    def test_missing_service_and_group(self):
        plan = self.check_plan()
        self.assertIn("sudo systemctl enable --now kiri.service", plan["recovery_steps"])
        self.assertIn("sudo usermod -aG kiri cmd", plan["recovery_steps"])
        self.assertTrue(any("Log out and back in" in x for x in plan["recovery_steps"]))
        self.assertTrue(plan["read_only"])

    def test_service_running_group_missing(self):
        plan = self.check_plan(service_active=True, reason="socket-permission-denied")
        self.assertNotIn("sudo systemctl enable --now kiri.service", plan["recovery_steps"])
        self.assertIn("sudo usermod -aG kiri cmd", plan["recovery_steps"])

    def test_account_group_set_session_stale(self):
        plan = self.check_plan(account=True, session=False)
        self.assertFalse(any("usermod" in x for x in plan["recovery_steps"]))
        self.assertTrue(any("Log out" in x for x in plan["recovery_steps"]))

    def test_service_ready_no_repair(self):
        plan = self.check_plan(account=True, session=True, reason="docker-api-ping-ok", service_active=True)
        self.assertTrue(plan["ready"])
        self.assertEqual(plan["recovery_steps"], [])

    def test_socket_permission_group_already_set(self):
        plan = self.check_plan(account=True, session=True,
                               reason="socket-permission-denied", service_active=True)
        self.assertTrue(any("do not chmod 666" in x for x in plan["recovery_steps"]))

    def test_cli_missing_no_privileged_action(self):
        plan = self.check_plan(installed=False)
        self.assertEqual(plan["reason"], "kiri-cli-missing")
        self.assertEqual(plan["recovery_steps"], [])


if __name__ == "__main__":
    unittest.main()
