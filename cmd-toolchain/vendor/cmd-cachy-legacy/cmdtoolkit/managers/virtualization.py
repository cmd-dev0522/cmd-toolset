from __future__ import annotations

import grp
import os
import pwd
import shutil
from pathlib import Path


class VirtualizationManager:
    INCUS_SYSCTL = Path("/etc/sysctl.d/99-cmd-cachy-incus.conf")

    def __init__(self, context, repositories, packages):
        self.context = context
        self.repositories = repositories
        self.packages = packages
        self.runner = context.runner

    def manifest(self):
        return self.packages.manifest().get("virtualization", {})

    def entries(self, name):
        return list(self.manifest().get(name, []))

    def install_entries(self, name):
        self.runner.log(f"Installing virtualization group: {name}")
        for entry in self.entries(name):
            try:
                self.packages.install_entry(entry)
            except Exception as error:
                entry_name = entry["name"]
                self.runner.log(f"WARN {entry_name}: {error}")

    def remove_installed(self, names):
        installed = [name for name in names if self.repositories.installed(name)]
        if not installed:
            return True
        process = self.runner.run(["pacman", "-Rdd", "--noconfirm", *installed], check=False)
        if process.returncode != 0:
            packages = ", ".join(installed)
            raise RuntimeError(f"Could not remove conflicting container packages: {packages}")
        return True

    def enable_unit(self, unit):
        probe = self.runner.run(["systemctl", "list-unit-files", unit], check=False, capture=True)
        if probe.returncode != 0 or unit not in (probe.stdout or ""):
            self.runner.log(f"WARN systemd unit not found: {unit}")
            return False
        process = self.runner.run(["systemctl", "enable", "--now", unit], check=False)
        return process.returncode == 0

    def disable_unit(self, unit):
        probe = self.runner.run(["systemctl", "list-unit-files", unit], check=False, capture=True)
        if probe.returncode != 0 or unit not in (probe.stdout or ""):
            return True
        process = self.runner.run(["systemctl", "disable", "--now", unit], check=False)
        return process.returncode == 0

    def unit_enabled(self, unit):
        process = self.runner.run(["systemctl", "is-enabled", unit], check=False, capture=True)
        return process.returncode == 0

    def add_user_to_group(self, group_name):
        user = self.context.user
        if user == "root":
            return True
        try:
            group = grp.getgrnam(group_name)
            info = pwd.getpwnam(user)
        except KeyError:
            self.runner.log(f"WARN {group_name} user group is not available yet")
            return False
        memberships = os.getgrouplist(user, info.pw_gid)
        if group.gr_gid in memberships:
            return True
        process = self.runner.run(["usermod", "-aG", group_name, user], check=False)
        if process.returncode == 0:
            self.runner.log(f"Added {user} to {group_name} group; re-login is required")
            return True
        return False

    def add_user_to_incus_group(self):
        return self.add_user_to_group("incus")

    def install_containers(self):
        mode = self.context.config.container_mode
        if mode == "docker+podman":
            self.remove_installed(["podman-docker"])
            self.install_entries("docker")
            self.install_entries("podman")
            self.enable_unit("docker.service")
            self.add_user_to_group("docker")
            self.runner.log("Container mode docker+podman: Docker owns docker; Podman remains available as podman")
            return 0
        self.disable_unit("docker.service")
        self.disable_unit("docker.socket")
        self.remove_installed(["docker-compose", "docker-buildx", "docker"])
        self.install_entries("podman")
        self.install_entries("podman_docker")
        self.runner.log("Container mode docker=podman: podman-docker intentionally owns the docker command")
        return 0


    def install_dockhand(self):
        source = self.context.root / "dockhand/compose.yaml"
        target = Path("/opt/dockhand")
        data = Path("/var/lib/dockhand")
        target.mkdir(parents=True, exist_ok=True)
        data.mkdir(parents=True, exist_ok=True)
        (data / "stacks").mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target / "compose.yaml")
        socket = "/var/run/docker.sock"
        runtime = "docker"
        if self.context.config.container_mode == "docker=podman":
            self.enable_unit("podman.socket")
            socket = "/run/podman/podman.sock"
            runtime = "podman"
        env = f"DOCKHAND_PORT=3000\nCONTAINER_SOCKET={socket}\nDOCKHAND_DATA={data}\n"
        (target / ".env").write_text(env)
        process = self.runner.run([runtime, "compose", "--env-file", str(target / ".env"), "-f", str(target / "compose.yaml"), "up", "-d"], check=False)
        if process.returncode:
            raise RuntimeError("Dockhand compose deployment failed")
        self.runner.log(f"Dockhand deployed on port 3000 using local socket {socket}")
        return 0

    def configure_incus_forwarding(self):
        content = "net.ipv4.conf.all.forwarding=1\n"
        if not self.INCUS_SYSCTL.exists() or self.INCUS_SYSCTL.read_text() != content:
            self.INCUS_SYSCTL.write_text(content)
        process = self.runner.run(["sysctl", "-w", "net.ipv4.conf.all.forwarding=1"], check=False)
        return process.returncode == 0

    def install_incus(self):
        self.install_entries("incus")
        self.configure_incus_forwarding()
        self.enable_unit("incus.socket")
        self.enable_unit("incus-user.socket")
        self.add_user_to_incus_group()
        self.runner.log("Incus installed for containers and VMs; interactive incus admin init is intentionally not forced")
        return 0

    def distrobox_config_path(self):
        return self.context.user_home() / ".config/distrobox/distrobox.conf"

    def configure_distrobox(self):
        path = self.distrobox_config_path()
        missing = []
        current = path.parent
        while not current.exists() and current != self.context.user_home():
            missing.append(current)
            current = current.parent
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = path.read_text().splitlines() if path.exists() else []
        output = []
        found = False
        for line in lines:
            key = line.split("=", 1)[0].strip() if "=" in line else ""
            if key == "container_manager":
                output.append("container_manager=\"podman\"")
                found = True
            else:
                output.append(line)
        if not found:
            output.append("container_manager=\"podman\"")
        path.write_text("\n".join(output).rstrip() + "\n")
        if os.geteuid() == 0 and self.context.user != "root":
            info = pwd.getpwnam(self.context.user)
            for directory in reversed(missing):
                os.chown(directory, info.pw_uid, info.pw_gid)
            os.chown(path, info.pw_uid, info.pw_gid)
        return path

    def install_distrobox(self):
        self.install_entries("distrobox")
        path = self.configure_distrobox()
        self.runner.log(f"Distrobox configured to use rootless Podman: {path}")
        self.runner.log("Distrobox does not use Incus storage, sockets, bridges, or instance namespaces")
        return 0

    def install_vmware(self):
        try:
            self.packages.ensure_current_kernel_headers()
        except Exception as error:
            self.runner.log(f"WARN running-kernel headers: {error}")
        self.install_entries("vmware")
        self.runner.log("VMware packages installed only; VMware networking and USB services were not enabled or started")
        return 0

    def entry_status(self, entry):
        package_ok = any(self.repositories.installed(candidate) for candidate in entry["candidates"])
        commands = entry.get("verify", [])
        command_ok = True if not commands else any(shutil.which(name) for name in commands)
        return package_ok and command_ok

    def group_status(self, name):
        entries = self.entries(name)
        return bool(entries) and all(self.entry_status(entry) for entry in entries)

    def distrobox_uses_podman(self):
        path = self.distrobox_config_path()
        if not path.exists():
            return False
        for line in path.read_text().splitlines():
            if line.strip() == "container_manager=\"podman\"":
                return True
        return False

    def container_mode_status(self):
        mode = self.context.config.container_mode
        if mode == "docker+podman":
            docker_ok = self.repositories.installed("docker") and not self.repositories.installed("podman-docker")
            podman_ok = self.repositories.installed("podman")
            return docker_ok and podman_ok
        docker_engine_absent = not self.repositories.installed("docker")
        podman_docker_ok = self.repositories.installed("podman-docker")
        podman_ok = self.repositories.installed("podman")
        return docker_engine_absent and podman_docker_ok and podman_ok

    def special_checks(self, stages=None):
        enabled = lambda name: stages is None or stages.get(name, True)
        checks = []
        if enabled("containers"):
            checks.append((f"Container runtime policy ({self.context.config.container_mode})", self.container_mode_status(), True))
        if enabled("incus"):
            checks.extend([
                ("Incus container/VM packages", self.group_status("incus"), True),
                ("Incus socket", self.unit_enabled("incus.socket"), True),
                ("Incus restricted user socket", self.unit_enabled("incus-user.socket"), True),
                ("Incus IPv4 forwarding policy", self.INCUS_SYSCTL.exists(), True),
            ])
        if enabled("distrobox"):
            checks.extend([
                ("Distrobox + rootless Podman packages", self.group_status("distrobox"), True),
                ("Distrobox Podman isolation policy", self.distrobox_uses_podman(), True),
            ])
        if enabled("dockhand"):
            checks.append(("Dockhand deployment", Path("/opt/dockhand/compose.yaml").exists(), True))
        if enabled("vmware"):
            checks.append(("VMware optional packages", self.group_status("vmware"), True))
        return checks
