"""Kiri / Docker / Podman compatibility policy; tests never change host engines."""
import json
import os
from pathlib import Path
import socket
import socketserver
import stat
import tempfile
import threading
import unittest
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cmd_toolchain import container_engines as c


class PingHandler(socketserver.StreamRequestHandler):
    def handle(self):
        line = self.rfile.readline()
        while self.rfile.readline().strip():
            pass
        answer = b"OK" if b"/_ping" in line else b"{}"
        self.wfile.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: "
                         + str(len(answer)).encode() + b"\r\n\r\n" + answer)

class UnixTestServer(socketserver.UnixStreamServer):
    allow_reuse_address = True

class EngineModes(unittest.TestCase):
    def test_all_four_modes_map_exactly(self):
        expected = {
            "kiri+docker+podman": ({"kiri", "docker", "podman"}, "docker"),
            "kiri+docker==podman": ({"kiri", "podman"}, "podman"),
            "kiri+podman": ({"kiri", "podman"}, None),
            "kiri==docker+podman": ({"kiri", "podman"}, "kiri"),
        }
        self.assertEqual(set(c.MODES), set(expected))
        for name, (engines, provider) in expected.items():
            plan = c.mode_plan(name)
            self.assertEqual(set(plan["enabled"]), engines)
            self.assertEqual(plan["docker_api_provider"], provider)
            self.assertEqual(plan["docker_alias_enabled"], provider is not None)

    def test_aliases(self):
        self.assertEqual(c.canonical_mode("podman-as-docker"), "kiri+docker==podman")
        self.assertEqual(c.canonical_mode("kiri-as-docker"), "kiri==docker+podman")
        with self.assertRaises(ValueError):
            c.canonical_mode("docker-always")

    def test_sockets_separate(self):
        paths = c.socket_paths(uid=1000, home=Path("/home/test"), system="Linux")
        self.assertEqual(paths["kiri"], "/run/kiri/docker.sock")
        self.assertEqual(paths["docker"], "/var/run/docker.sock")
        self.assertEqual(paths["podman"], "/run/user/1000/podman/podman.sock")
        self.assertEqual(len(set(paths.values())), 3)

    def test_local_docker_router_never_sets_global_context(self):
        for name, target in (
            ("kiri+docker+podman", "docker"),
            ("kiri+docker==podman", "podman"),
            ("kiri==docker+podman", "kiri"),
        ):
            args, environment = c.engine_command(name, "docker-api", ["ps"])
            self.assertEqual(args[0], "podman" if target == "podman" else "docker")
            if target != "podman":
                self.assertEqual(environment["DOCKER_HOST"], "unix://" + c.socket_paths()[target])
                self.assertEqual(args[1:3], ["--host", environment["DOCKER_HOST"]])
        with self.assertRaises(ValueError):
            c.engine_command("kiri+podman", "docker-api", ["ps"])

    def test_no_cross_engine_execution_or_fallback(self):
        with self.assertRaises(ValueError):
            c.engine_command("kiri+podman", "docker", ["ps"])
        with self.assertRaises(ValueError):
            c.engine_command("kiri+docker==podman", "docker", ["ps"])
        with self.assertRaises(ValueError):
            c.engine_command("kiri+docker+podman", "kiri", [])
        result = c.execute_host("kiri+docker+podman", "kiri", ["ps"], dry_run=True)
        self.assertIn("/run/kiri/docker.sock", result["docker_host"])
        self.assertFalse(result["executed"])

    def test_mode_status_missing_backend_is_explicit(self):
        paths = {"docker": "/tmp/docker.sock", "kiri": "/tmp/kiri.sock",
                 "podman": "/tmp/podman.sock"}
        state = c.mode_status("kiri+docker+podman", paths=paths,
            which=lambda x: "/usr/bin/" + x if x != "kiri" else None,
            probe=lambda path: {"ready": path.endswith("/docker.sock"),
                                "reason": "test"})
        self.assertFalse(state["all_api_sockets_ready"])
        self.assertTrue(state["docker_alias_ready"])
        self.assertEqual(state["engines"]["kiri"]["status"], "not-installed")

    def test_write_config_atomic_and_private(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config" / "engines.json"
            result = c.write_config("kiri-as-docker", path=path)
            self.assertFalse(result["applied_to_services"])
            self.assertEqual(c.read_config(path)["mode"], "kiri==docker+podman")
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_unsafe_config_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            actual = Path(directory) / "actual.json"
            actual.write_text("test")
            link = Path(directory) / "config.json"
            link.symlink_to(actual)
            with self.assertRaises(ValueError):
                c.write_config("kiri+podman", path=link)
            with self.assertRaises(ValueError):
                c.read_config(link)
            self.assertEqual(actual.read_text(), "test")

    def test_real_unix_ping(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "test.sock")
            server = UnixTestServer(path, PingHandler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                self.assertTrue(c.probe_socket(path)["ready"])
                self.assertFalse(c.probe_socket(path + ".missing")["ready"])
            finally:
                server.shutdown()
                server.server_close()
                thread.join(2)

    def test_no_implicit_engine_switch(self):
        plan = c.mode_plan("kiri+docker+podman")
        self.assertIn("switch the global docker context", plan["does_not"])
        self.assertIn("migrate volumes or images", plan["does_not"])


if __name__ == "__main__":
    unittest.main()
