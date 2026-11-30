"""Read-only Docker access plans; no host service/group changes."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from cmd_toolchain.container_engines import docker_access_plan


class DockerAccessRecoveryTests(unittest.TestCase):
    def check_plan(self, *, account=False, session=False, reason="socket-permission-denied", installed=True):
        with patch("cmd_toolchain.container_engines.pwd.getpwuid", return_value=SimpleNamespace(pw_name="developer")), \
             patch("cmd_toolchain.container_engines.grp.getgrnam", return_value=SimpleNamespace(gr_gid=956)), \
             patch("cmd_toolchain.container_engines.os.getgrouplist", return_value=[1000, 956] if account else [1000]), \
             patch("cmd_toolchain.container_engines.os.getgroups", return_value=[1000, 956] if session else [1000]), \
             patch("cmd_toolchain.container_engines.os.getgid", return_value=1000), \
             patch("cmd_toolchain.container_engines.os.getegid", return_value=1000):
            return docker_access_plan(
                probe=lambda _: {"ready": reason == "docker-api-ping-ok", "reason": reason},
                which=lambda _: "/usr/bin/docker" if installed else None,
            )

    def test_missing_group(self):
        plan = self.check_plan()
        self.assertIn("sudo usermod -aG docker developer", plan["recovery_steps"])
        self.assertTrue(any("newgrp docker" in x for x in plan["recovery_steps"]))
        self.assertTrue(plan["read_only"])

    def test_stale_login(self):
        plan = self.check_plan(account=True)
        self.assertFalse(any("usermod" in x for x in plan["recovery_steps"]))
        self.assertTrue(any("newgrp docker" in x for x in plan["recovery_steps"]))

    def test_missing_daemon(self):
        plan = self.check_plan(account=True, session=True, reason="socket-not-present")
        self.assertIn("sudo systemctl enable --now docker.service", plan["recovery_steps"])

    def test_ready_has_no_changes(self):
        plan = self.check_plan(account=True, session=True, reason="docker-api-ping-ok")
        self.assertTrue(plan["ready"])
        self.assertEqual(plan["recovery_steps"], [])

    def test_socket_ownership_not_world_writable(self):
        plan = self.check_plan(account=True, session=True)
        self.assertTrue(any("do not chmod 666" in x for x in plan["recovery_steps"]))
        self.assertFalse(any(x.startswith("sudo chmod") for x in plan["recovery_steps"]))

    def test_cli_missing(self):
        self.assertEqual(self.check_plan(installed=False)["reason"], "docker-cli-missing")


if __name__ == "__main__":
    unittest.main()
