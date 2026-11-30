from __future__ import annotations

import argparse
import os
import shutil
import subprocess

from .commands import RoleManager


class MotdManager:
    role_lines = [
        ("💙 Blue Teamer", "blue"),
        ("🐞 Bug Bounty Hunter", "bountyhunter"),
        ("🍘 Cracker Specialist", "cracker"),
        ("💀 DoS Tester", "dos"),
        ("🎓 Enthusiast Student", "student"),
        ("🔍 Forensic Analyst", "forensic"),
        ("🦠 Malware Analyst", "malware"),
        ("📱 Mobile Analyst", "mobile"),
        ("🌐 Network Analyst", "network"),
        ("🕵️ OSINT Specialist", "osint"),
        ("❤️ Red Teamer", "red"),
        ("🕸️ Web Pentester", "web"),
    ]

    def __init__(self, context):
        self.context = context
        self.roles = RoleManager(context)

    @property
    def override_path(self):
        return self.context.config.motd_user_override

    def custom_text(self):
        if self.override_path.exists():
            return self.override_path.read_text().rstrip()
        if self.context.default_motd_path.exists():
            return self.context.default_motd_path.read_text().rstrip()
        return ""

    def set_custom(self, text: str):
        self.override_path.parent.mkdir(parents=True, exist_ok=True)
        suffix = "\n" if text else ""
        self.override_path.write_text(f"{text.rstrip()}{suffix}")

    def edit_custom(self):
        self.override_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.override_path.exists():
            default = self.context.default_motd_path.read_text() if self.context.default_motd_path.exists() else ""
            self.override_path.write_text(default)
        editor = os.environ.get("EDITOR") or ("hx" if shutil.which("hx") else "vi")
        return subprocess.call([editor, str(self.override_path)])

    def reset_custom(self):
        self.override_path.unlink(missing_ok=True)

    def render(self, fastfetch=True):
        if fastfetch and shutil.which("fastfetch"):
            subprocess.call(["fastfetch"])
        print("\n🔥Choose your Hacking Role🔥\n")
        for label, role in self.role_lines:
            decorated = f"{label}:"
            print(f"{decorated:<24} cyber-toolkit {role}")
        print(f"\nCurrent Role: {self.roles.current()}")
        print("\n🚀Getting Started🚀\n")
        print("mirrorxx:                check for fastest Arch Linux mirrors.")
        print("cachyos-rate-mirrors:    check for fastest CachyOS Linux mirrors.")
        print("rbm:                     check for fastest BlackArch mirrors.")
        print("rcm:                     check for fastest Chaotic AUR mirrors.")
        print("init-keys:               reinitialize and populate repository keys.")
        print("sudo pacman -Syyu:       update Cachy OS packages.")
        print("\n\nAre you ready to Learn, Play and Hack?\n")
        print("Hack The Box commands:\n")
        print("htb-toolkit -h:          discover and play Hack The Box!")
        print("htb-toolkit -k reset:    reset your Hack The Box App Token.")
        print("sudo kill openvpn:       terminate OpenVPN.")
        custom = self.custom_text()
        if custom:
            print(f"\n{custom}")
        motd = self.context.command("motd")
        print(f"\n---------------------------------------------------------------\n            Run {motd} for showing this message\n---------------------------------------------------------------")
        return 0

    def execute(self, argv):
        parser = argparse.ArgumentParser(description="Show or manage the shell welcome message")
        group = parser.add_mutually_exclusive_group()
        group.add_argument("--set", metavar="TEXT")
        group.add_argument("--edit", action="store_true")
        group.add_argument("--clear", action="store_true")
        group.add_argument("--reset", action="store_true")
        group.add_argument("--source", action="store_true")
        parser.add_argument("--no-fastfetch", action="store_true")
        args = parser.parse_args(argv)
        if args.set is not None:
            self.set_custom(args.set)
            return 0
        if args.clear:
            self.set_custom("")
            return 0
        if args.reset:
            self.reset_custom()
            return 0
        if args.edit:
            return self.edit_custom()
        if args.source:
            active = self.override_path if self.override_path.exists() else self.context.default_motd_path
            print(active)
            return 0
        return self.render(fastfetch=not args.no_fastfetch)
