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

    def test_numeric_uid_without_passwd_entry(self):
        from cmd_toolchain.container_engines import kiri_access_plan, mode_status
        with (patch("cmd_toolchain.container_engines.pwd.getpwuid", side_effect=KeyError("unknown UID")),
              patch("cmd_toolchain.container_engines.os.getuid", return_value=1002),
              patch("cmd_toolchain.container_engines.grp.getgrnam", return_value=SimpleNamespace(gr_gid=956)),
              patch("cmd_toolchain.container_engines.os.getgrouplist") as group_list):
            probe = lambda _: {"ready": False, "reason": "socket-permission-denied"}
            which = lambda name: "/usr/bin/" + name if name != "systemctl" else None
            for plan in (docker_access_plan(probe=probe, which=which),
                         kiri_access_plan(probe=probe, which=which, service_active=False)):
                self.assertEqual(plan["user"], "uid:1002")
                self.assertFalse(plan["named_account"])
                self.assertFalse(any("usermod" in x for x in plan["recovery_steps"]))
                self.assertTrue(plan["read_only"])
            mode_status("kiri+docker+podman", probe=probe, which=which)
            group_list.assert_not_called()


if __name__ == "__main__":
    unittest.main()
