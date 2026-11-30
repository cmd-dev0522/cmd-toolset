"""Kiri, Docker and Podman coexistence policy and local explicit engine router.

No daemon installation, service start/stop, global docker context change,
socket takeover, image migration or host package change occurs here.

Kiri's Linux Docker API endpoint is /run/kiri/docker.sock. On macOS it is
~/.kiri/run/docker.sock. Podman's Docker compatibility requires a live
podman system service; native Podman CLI does not.

No remote API route may execute local engine subprocesses from this module.
"""
from __future__ import annotations

import http.client
import grp
import pwd
import json
import os
from pathlib import Path
import platform
import shutil
import socket
import stat
import subprocess
import tempfile
from dataclasses import dataclass

CONFIG_VERSION = 1
DEFAULT_MODE = "kiri+docker+podman"
CONFIG_DIR = Path.home() / ".config" / "cmd-toolchain"
CONFIG_PATH = CONFIG_DIR / "container-engines.json"

@dataclass(frozen=True)
class Mode:
    name: str
    engines: tuple[str, ...]
    docker_api: str | None
    description: str

MODES = {
    "kiri+docker+podman": Mode(
        "kiri+docker+podman", ("kiri", "docker", "podman"), "docker",
        "Three independent engines. Docker remains the default Docker API."),
    "kiri+docker==podman": Mode(
        "kiri+docker==podman", ("kiri", "podman"), "podman",
        "Podman provides the Docker API alias; Kiri is independent; no dockerd."),
    "kiri+podman": Mode(
        "kiri+podman", ("kiri", "podman"), None,
        "Two independent engines; no Docker CLI alias or dockerd."),
    "kiri==docker+podman": Mode(
        "kiri==docker+podman", ("kiri", "podman"), "kiri",
        "Kiri provides the Docker API alias; Podman is independent; no dockerd."),
}
SHORT_NAMES = {
    "all-separate": "kiri+docker+podman",
    "podman-as-docker": "kiri+docker==podman",
    "kiri-and-podman": "kiri+podman",
    "kiri-as-docker": "kiri==docker+podman",
}

def canonical_mode(value: str) -> str:
    name = SHORT_NAMES.get(value, value)
    if name not in MODES:
        raise ValueError("Invalid mode; choose one of: " + ", ".join(MODES))
    return name

def socket_paths(*, uid: int | None = None, home: Path | None = None,
                 system: str | None = None) -> dict[str, str]:
    """Canonical, independent sockets; never overwrite /var/run/docker.sock."""
    uid = os.getuid() if uid is None else uid
    home = Path.home() if home is None else home
    system = platform.system() if system is None else system
    docker_path = str(home / ".docker/run/docker.sock") if system == "Darwin" else "/var/run/docker.sock"
    kiri_path = str(home / ".kiri/run/docker.sock") if system in ("Darwin", "Windows") else "/run/kiri/docker.sock"
    podman_path = f"/run/user/{uid}/podman/podman.sock"
    return {"docker": docker_path, "kiri": kiri_path, "podman": podman_path}

def mode_plan(mode: str, *, paths: dict[str, str] | None = None) -> dict:
    normalized = canonical_mode(mode)
    profile = MODES[normalized]
    endpoints = paths or socket_paths()
    return {
        "mode": profile.name,
        "enabled": list(profile.engines),
        "docker_api_provider": profile.docker_api,
        "docker_alias_enabled": profile.docker_api is not None,
        "separate_sockets": {engine: endpoints[engine] for engine in profile.engines},
        "description": profile.description,
        "does_not": [
            "replace /var/run/docker.sock", "switch the global docker context",
            "stop or remove any daemon", "migrate volumes or images",
            "merge storage across engines", "rebind existing running Compose projects",
        ],
    }

def read_config(path: Path = CONFIG_PATH) -> dict:
    if path.is_symlink():
        raise ValueError("Refusing symlinked engine config")
    if not path.exists():
        return {"version": CONFIG_VERSION, "mode": DEFAULT_MODE,
                "configured": False, "applied_to_services": False}
    if not path.is_file():
        raise ValueError("Engine config must be a regular file")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != CONFIG_VERSION:
        raise ValueError("Invalid engine config schema")
    mode = canonical_mode(data.get("mode", ""))
    return {"version": CONFIG_VERSION, "mode": mode, "configured": True,
            "applied_to_services": False}

def write_config(mode: str, *, path: Path = CONFIG_PATH) -> dict:
    name = canonical_mode(mode)
    directory = path.parent
    if directory.is_symlink() or path.is_symlink():
        raise ValueError("Refusing symlinked config or parent")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".container-engines-", dir=directory)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            json.dump({"version": CONFIG_VERSION, "mode": name}, output, indent=2)
            output.write("\n")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return {"config": str(path), **mode_plan(name),
            "saved": True, "applied_to_services": False}

class UnixHTTP(http.client.HTTPConnection):
    def __init__(self, path: str, timeout: float = 2.0):
        super().__init__("localhost", timeout=timeout)
        self._path = path

    def connect(self):
        connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        connection.settimeout(self.timeout)
        connection.connect(self._path)
        self.sock = connection

def probe_socket(path: str) -> dict:
    endpoint = Path(path)
    if not endpoint.exists() or not stat.S_ISSOCK(endpoint.stat().st_mode):
        return {"ready": False, "reason": "socket-not-present"}
    try:
        conn = UnixHTTP(path)
        try:
            conn.request("GET", "/_ping")
            response = conn.getresponse()
            response.read(1024)
            if response.status >= 400:
                return {"ready": False, "reason": "api-ping-failed",
                        "http_status": response.status}
        finally:
            conn.close()
        return {"ready": True, "reason": "docker-api-ping-ok"}
    except (OSError, http.client.HTTPException) as exc:
        return {"ready": False, "reason": "socket-permission-denied" if isinstance(exc, PermissionError) else "socket-not-accessible",
                "detail": type(exc).__name__}

def _account_identity():
    """Numeric container UIDs may legitimately lack a passwd database entry."""
    try:
        return pwd.getpwuid(os.getuid()).pw_name, True
    except KeyError:
        return f"uid:{os.getuid()}", False


def _group_access(group_name, user, named_account):
    try:
        gid = grp.getgrnam(group_name).gr_gid
    except KeyError:
        return False, False
    account_member = named_account and gid in os.getgrouplist(user, os.getgid())
    session_member = gid in set(os.getgroups()) | {os.getgid(), os.getegid()}
    return account_member, session_member


def docker_access_plan(*, probe=probe_socket, which=shutil.which):
    """Inspect Docker access and give explicit, narrowly scoped recovery steps.

    Never execute sudo, change socket permissions, or switch Docker contexts.
    Group membership in the account database can differ from this process.
    """
    path = "/var/run/docker.sock"
    user, named_account = _account_identity()
    account_member, session_member = _group_access("docker", user, named_account)
    state = probe(path)
    installed = bool(which("docker"))
    actions = []
    reason = state["reason"]
    if not installed:
        reason = "docker-cli-missing"
    elif not state["ready"]:
        if reason == "socket-not-present":
            actions.append("sudo systemctl enable --now docker.service")
        if reason in ("socket-permission-denied", "socket-not-present"):
            if not named_account:
                actions.append("Numeric UID has no local account; configure the container user and socket group in its deployment.")
            elif not account_member:
                actions.append(f"sudo usermod -aG docker {user}")
            if named_account and not session_member:
                actions.append("Log out of the desktop session and log back in; or run newgrp docker in a new shell.")
            if account_member and session_member and reason == "socket-permission-denied":
                actions.append("Inspect socket ownership and Docker service configuration; do not chmod 666 the Docker socket.")
        elif reason == "socket-not-accessible":
            actions.append("systemctl status docker.service")
            actions.append("journalctl -u docker.service -n 50 --no-pager")
    if actions:
        actions.append("docker --host unix:///var/run/docker.sock info")
    return {"installed": installed, "ready": installed and state["ready"], "reason": reason,
            "user": user, "named_account": named_account, "socket": path, "account_in_docker_group": account_member,
            "session_in_docker_group": session_member, "recovery_steps": actions,
            "warning": "Docker group membership grants root-equivalent access. Run only the needed commands yourself.",
            "read_only": True}

def kiri_access_plan(*, probe=probe_socket, which=shutil.which, service_active=None):
    """Diagnose Kiri service and group access without changing the host."""
    path = socket_paths()["kiri"]
    user, named_account = _account_identity()
    account_member, session_member = _group_access("kiri", user, named_account)
    state = probe(path)
    installed = bool(which("kiri"))
    if service_active is None and platform.system() == "Linux" and which("systemctl"):
        service_active = subprocess.run(
            ["systemctl", "is-active", "--quiet", "kiri.service"],
            check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        ).returncode == 0
    actions = []
    reason = state["reason"] if installed else "kiri-cli-missing"
    if installed and not state["ready"]:
        if service_active is False:
            actions.append("sudo systemctl enable --now kiri.service")
        if not named_account:
            actions.append("Numeric UID has no local account; configure the container user and socket group in its deployment.")
        elif not account_member:
            actions.append(f"sudo usermod -aG kiri {user}")
        if named_account and not session_member:
            actions.append("Log out and back in to activate Kiri group membership.")
        if state["reason"] == "socket-permission-denied" and account_member and session_member:
            actions.append("Inspect Kiri socket ownership; do not chmod 666 the socket.")
        elif state["reason"] == "socket-not-accessible" and service_active:
            actions.append("Check systemctl status kiri.service and journalctl -u kiri.service.")
        actions.append("kiri ps")
    return {
        "installed": installed, "ready": installed and state["ready"],
        "reason": reason, "user": user, "named_account": named_account, "socket": path,
        "service_active": service_active,
        "account_in_kiri_group": account_member,
        "session_in_kiri_group": session_member,
        "recovery_steps": actions,
        "warning": "Kiri group access grants privileged container control. Run only the needed commands yourself.",
        "read_only": True,
    }

def engine_status(name: str, *, paths: dict[str, str] | None = None,
                  which=shutil.which, probe=probe_socket) -> dict:
    if name not in ("docker", "kiri", "podman"):
        raise ValueError("Unknown container engine: " + str(name))
    path = (paths or socket_paths())[name]
    executable = which(name)
    socket_state = probe(path)
    installed = bool(executable)
    recovery = []
    if name == "kiri" and not installed:
        recovery = ["Not installed: select Kiri and F5 for interactive AUR installation (kiri-bin), or install kiri-desktop-bin instead.", "https://aur.archlinux.org/packages/kiri-bin"]
    elif name == "kiri" and not socket_state["ready"]:
        recovery = (kiri_access_plan(probe=probe, which=which)["recovery_steps"]
                    if paths is None else
                    ["Run cmd-toolset-cli engines kiri-access for host setup diagnostics."])
    elif name == "docker" and not socket_state["ready"] and paths is None:
        recovery = docker_access_plan(probe=probe, which=which)["recovery_steps"]
    return {
        "recovery_steps": recovery,
        "engine": name, "installed": installed,
        "command": executable or None,
        "socket": path,
        "docker_api_ready": socket_state["ready"],
        "reason": socket_state["reason"],
        "status": ("ready" if socket_state["ready"] else
                   "installed-unavailable" if installed else "not-installed"),
        "native_cli_available": installed,
        "experimental": name == "kiri",
    }

def mode_status(mode: str, *, paths: dict[str, str] | None = None,
                which=shutil.which, probe=probe_socket) -> dict:
    config = mode_plan(mode, paths=paths)
    conditions = {
        name: engine_status(name, paths=paths, which=which, probe=probe)
        for name in config["enabled"]
    }
    provider = config["docker_api_provider"]
    return {
        **config, "engines": conditions,
        "all_api_sockets_ready": all(item["docker_api_ready"] for item in conditions.values()),
        "docker_alias_ready": (
            conditions[provider]["docker_api_ready"] if provider else None
        ),
    }

def engine_command(mode: str, engine: str, args: list[str],
                   *, paths: dict[str, str] | None = None) -> tuple[list[str], dict[str, str]]:
    """Build an explicit host CLI invocation; never mutate the caller env."""
    profile = MODES[canonical_mode(mode)]
    if not args:
        raise ValueError("Specify container CLI arguments after --")
    if engine == "docker-api":
        if profile.docker_api is None:
            raise ValueError("This mode intentionally has no Docker alias")
        engine = profile.docker_api
    if engine not in profile.engines:
        raise ValueError("Engine " + engine + " is not active in mode " + profile.name)
    destinations = paths or socket_paths()
    env = os.environ.copy()
    env.pop("DOCKER_CONTEXT", None)
    env.pop("CONTAINER_HOST", None)
    if engine == "podman":
        # Native Podman does not require a daemon or Podman API socket.
        return ["podman", *args], env
    env["DOCKER_HOST"] = "unix://" + destinations[engine]
    # An explicit --host flag wins over any cached currentContext in config.
    return ["docker", "--host", env["DOCKER_HOST"], *args], env

def execute_host(mode: str, engine: str, args: list[str],
                 *, dry_run: bool = False, which=shutil.which) -> dict:
    cmd, env = engine_command(mode, engine, args)
    if dry_run:
        return {"executed": False, "command": cmd,
                "docker_host": env.get("DOCKER_HOST"), "mode": canonical_mode(mode)}
    if not which(cmd[0]):
        raise RuntimeError("Required local CLI is missing: " + cmd[0])
    # Kiri and Docker API calls require the selected engine's socket; never
    # fall back to the default Docker daemon on a failed Kiri connection.
    if cmd[0] == "docker":
        socket_path = env["DOCKER_HOST"].removeprefix("unix://")
        status = probe_socket(socket_path)
        if not status["ready"]:
            steps = docker_access_plan()["recovery_steps"] if socket_path == "/var/run/docker.sock" else []
            raise RuntimeError("Selected engine socket is unavailable: " + socket_path +
                               ("; " + "; ".join(steps) if steps else ""))
    result = subprocess.run(cmd, env=env, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"Engine command returned {result.returncode}")
    return {"executed": True, "exit_code": result.returncode, "engine": engine}
