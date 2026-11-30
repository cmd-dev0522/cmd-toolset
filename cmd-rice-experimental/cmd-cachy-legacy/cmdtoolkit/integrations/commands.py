from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


class RoleManager:
    roles = {
        "blue": "💙 Blue Teamer",
        "bountyhunter": "🐞 Bug Bounty Hunter",
        "cracker": "🍘 Cracker Specialist",
        "dos": "💀 DoS Tester",
        "student": "🎓 Enthusiast Student",
        "forensic": "🔍 Forensic Analyst",
        "malware": "🦠 Malware Analyst",
        "mobile": "📱 Mobile Analyst",
        "network": "🌐 Network Analyst",
        "osint": "🕵️ OSINT Specialist",
        "red": "❤️ Red Teamer",
        "web": "🕸️ Web Pentester",
    }

    def __init__(self, context):
        self.context = context
        self.state = Path.home() / ".config/cmd-cachyos-stack/roles.json"

    def read(self):
        try:
            values = json.loads(self.state.read_text())
            return [value for value in values if value in self.roles]
        except Exception:
            return []

    def write(self, values):
        self.state.parent.mkdir(parents=True, exist_ok=True)
        self.state.write_text(f"{json.dumps(values, indent=2)}\n")

    def current(self):
        values = self.read()
        if not values:
            return "None"
        return ", ".join(self.roles[value] for value in values)

    def execute(self, argv):
        motd = self.context.command("motd")
        parser = argparse.ArgumentParser(description=f"Manage roles shown by {motd}")
        subparsers = parser.add_subparsers(dest="command", required=True)
        subparsers.add_parser("list")
        add = subparsers.add_parser("add")
        add.add_argument("role", choices=self.roles)
        remove = subparsers.add_parser("remove")
        remove.add_argument("role", choices=self.roles)
        replace = subparsers.add_parser("set")
        replace.add_argument("roles", nargs="+", choices=self.roles)
        subparsers.add_parser("reset")
        args = parser.parse_args(argv)
        values = self.read()
        if args.command == "add" and args.role not in values:
            values.append(args.role)
            self.write(values)
        elif args.command == "remove":
            values = [value for value in values if value != args.role]
            self.write(values)
        elif args.command == "set":
            values = list(dict.fromkeys(args.roles))
            self.write(values)
        elif args.command == "reset":
            values = []
            self.write(values)
        print("None" if not values else ", ".join(self.roles[value] for value in values))
        return 0


class TuiProjectManager:
    def __init__(self, context):
        self.context = context

    def run(self, command, cwd=None):
        subprocess.check_call(command, cwd=cwd)

    def textual(self, path: Path):
        path.mkdir(parents=True, exist_ok=True)
        self.run(["pixi", "init"], path)
        self.run(["pixi", "add", "python"], path)
        self.run(["pixi", "add", "--pypi", "textual"], path)
        code = """from textual.app import App, ComposeResult
from textual.widgets import Footer, Header, Static


class Demo(App):
    def compose(self) -> ComposeResult:
        yield Header()
        yield Static(\"cmd-cachyos-stack / Textual\")
        yield Footer()


if __name__ == \"__main__\":
    Demo().run()
"""
        (path / "app.py").write_text(code)
        print(f"Created {path}. Run: cd {path} && pixi run python app.py")

    def bubbletea(self, path: Path):
        path.mkdir(parents=True, exist_ok=True)
        self.run(["go", "mod", "init", path.name], path)
        self.run(["go", "get", "github.com/charmbracelet/bubbletea@latest"], path)
        code = """package main

import (
    \"fmt\"
    \"os\"
    tea \"github.com/charmbracelet/bubbletea\"
)

type model struct{}

func (model) Init() tea.Cmd { return nil }
func (model) Update(msg tea.Msg) (tea.Model, tea.Cmd) {
    switch msg := msg.(type) {
    case tea.KeyMsg:
        if msg.String() == \"q\" || msg.String() == \"ctrl+c\" {
            return model{}, tea.Quit
        }
    }
    return model{}, nil
}
func (model) View() string { return \"cmd-cachyos-stack / Bubble Tea\\nPress q to quit.\\n\" }
func main() {
    if _, err := tea.NewProgram(model{}).Run(); err != nil {
        fmt.Println(err)
        os.Exit(1)
    }
}
"""
        (path / "main.go").write_text(code)
        print(f"Created {path}. Run: cd {path} && go run .")

    def rust(self, path: Path, tachyonfx=False):
        self.run(["cargo", "new", "--bin", str(path)])
        self.run(["cargo", "add", "ratatui"], path)
        if tachyonfx:
            self.run(["cargo", "add", "tachyonfx"], path)
        label = "TachyonFX + Ratatui" if tachyonfx else "Ratatui"
        code = f"fn main() {{ println!(\"cmd-cachyos-stack / {label} project ready\"); }}\n"
        (path / "src/main.rs").write_text(code)
        print(f"Created {path}. Run: cd {path} && cargo run")

    def execute(self, argv):
        parser = argparse.ArgumentParser(description="Create starter projects for the configured TUI frameworks")
        parser.add_argument("framework", choices=["textual", "bubbletea", "ratatui", "tachyonfx"])
        parser.add_argument("path")
        args = parser.parse_args(argv)
        path = Path(args.path).expanduser().resolve()
        actions = {
            "textual": lambda: self.textual(path),
            "bubbletea": lambda: self.bubbletea(path),
            "ratatui": lambda: self.rust(path),
            "tachyonfx": lambda: self.rust(path, True),
        }
        actions[args.framework]()
        return 0


class MirrorCommandManager:
    def __init__(self, context):
        self.context = context
        self.runner = context.runner

    def require_rate_mirrors(self):
        if not shutil.which("rate-mirrors"):
            raise RuntimeError("rate-mirrors is not installed")

    def rate(self, target: str, destination: Path):
        self.require_rate_mirrors()
        with tempfile.NamedTemporaryFile(prefix="cmd-mirrors-", delete=False) as temporary:
            temp_path = Path(temporary.name)
        try:
            self.runner.run(["rate-mirrors", "--allow-root", f"--save={temp_path}", target])
            self.runner.run(["sudo", "install", "-m", "0644", "-b", str(temp_path), str(destination)])
            self.runner.run(["sudo", "pacman", "-Syy"])
        finally:
            temp_path.unlink(missing_ok=True)
        return 0

    def mirrorxx(self):
        return self.rate("arch", Path("/etc/pacman.d/mirrorlist"))

    def rbm(self):
        return self.rate("blackarch", Path("/etc/pacman.d/blackarch-mirrorlist"))

    def rcm(self):
        return self.rate("chaotic-aur", Path("/etc/pacman.d/chaotic-mirrorlist"))

    def init_keys(self):
        self.runner.run(["sudo", "pacman-key", "--init"])
        self.runner.run(["sudo", "pacman-key", "--populate"])
        self.runner.run(["sudo", "pacman", "-Syy"])
        return 0


class CyberToolkitProxy:
    def __init__(self, context):
        self.context = context
        self.roles = RoleManager(context)

    def execute(self, argv):
        return_code = subprocess.call(["/usr/bin/cyber-toolkit", *argv])
        if return_code == 0 and argv and argv[0] in self.roles.roles:
            owner = os.environ.get("SUDO_USER") if os.geteuid() == 0 else None
            if owner and owner != "root":
                role_name = self.context.command("role")
                role_command = f"/usr/local/bin/{role_name}"
                subprocess.call(
                    ["runuser", "-u", owner, "--", role_command, "add", argv[0]],
                    stdout=subprocess.DEVNULL,
                )
            else:
                values = self.roles.read()
                if argv[0] not in values:
                    values.append(argv[0])
                    self.roles.write(values)
        return return_code
