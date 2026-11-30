"""CMD Toolset TUI launcher: Textual UI with lazy optional framework import."""
from __future__ import annotations
import json
import sys
import importlib.util
from pathlib import Path
from .os_detect import current
from .extensions import load
from .tui_model import load_catalog, read_settings, ui_summary

HELP = """CMD Toolset Textual TUI
Usage: cmd-toolset            interactive Textual terminal UI
       cmd-toolset --check    read-only TUI diagnostic
       cmd-toolset --help     this help

Headless commands: cmd-toolset-cli doctor | install | repos | engines ...
Original CMD-CachyOS layout on CachyOS: j/k, 1–9/0, Tab, Space, / search,
:plan preview, F5 installation confirmation, Ctrl+S save, :theme, Ctrl+Q exit.
On Athena, the alternate Textual interface uses Ctrl+P and Ctrl+I.
"""

def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args in (["--help"], ["-h"]):
        print(HELP)
        return 0
    if args not in ([], ["--check"]):
        print("cmd-toolset is a Textual TUI. Use cmd-toolset-cli for commands.", file=sys.stderr)
        return 2
    try:
        profile=current()
        extension=load(profile)
        settings=read_settings()
        catalog=load_catalog(profile)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"CMD Toolset startup failed: {exc}",file=sys.stderr)
        return 2
    if args == ["--check"]:
        report=ui_summary(profile,settings,extension,catalog)
        report["framework"]="Textual"
        if profile.variant == "cachyos":
            classic_source = Path(__file__).resolve().parents[2] / "cmd-rice-experimental" / "cmd-cachy-legacy" / "cmdtoolkit" / "tui" / "app.py"
            report["active_layout"] = "original-cmd-cachy-textual" if classic_source.is_file() else "modern-textual-fallback"
            report["original_ui_source_available"] = classic_source.is_file()
        print(json.dumps(report,indent=2))
        return 0
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("Interactive terminal required. Use cmd-toolset-cli or cmd-toolset --check.",file=sys.stderr)
        return 2
    try:
        if profile.variant == "cachyos":
            adapter = Path(__file__).resolve().parents[2] / "cmd-toolchain-cachy" / "classic_ui.py"
            if adapter.is_file():
                spec = importlib.util.spec_from_file_location("cmd_toolset_classic_cachy", adapter)
                if spec is None or spec.loader is None:
                    raise RuntimeError("Cannot load classic CachyOS TUI adapter")
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                if module.classic_available():
                    result = module.run_original_classic(profile, extension, settings)
                else:
                    print("Original CMD-CachyOS UI archive is missing. Using the modern Textual fallback.", file=sys.stderr)
                    from .tui_textual import CMDToolsetTextual
                    result = CMDToolsetTextual(profile,extension,settings,catalog).run()
            else:
                from .tui_textual import CMDToolsetTextual
                result = CMDToolsetTextual(profile,extension,settings,catalog).run()
        else:
            from .tui_textual import CMDToolsetTextual
            result = CMDToolsetTextual(profile,extension,settings,catalog).run()
    except ModuleNotFoundError as exc:
        if exc.name in ("textual","rich"):
            print("Python Textual is required. On CachyOS install python-textual with pacman, or install the optional 'tui' extra into a user venv.",file=sys.stderr)
            return 2
        raise
    from .install import command, execute
    if result:
        # Terminal and sudo access are restored *after* Textual exits.
        # Explicitly confirmed full -Syu is distinct from missing-only install.
        try:
            if isinstance(result, dict) and result.get("action") == "install_selection":
                from .installation_pipeline import install_selection
                outcome = install_selection(
                    result.get("packages", []),
                    result.get("addons", []),
                    result.get("roles", []),
                    engines=result.get("engines", []),
                    kali_tools=result.get("kali_tools", []),
                    allow_source=bool(result.get("allow_source", False)),
                    repo_setup_enabled=bool(result.get("repo_setup_enabled", False)),
                    repo_sources=result.get("repo_sources", []),
                    configure_flatpak=bool(result.get("configure_flatpak", False)),
                    nix_scope=result.get("nix_scope", "single-user"),
                    apply=True,
                )
                print("Authorized CMD Toolset unified installation:", outcome)
            elif isinstance(result, dict) and result.get("action") == "install_athena_roles":
                from .cyber_roles import install_roles
                outcome = install_roles(result["roles"], apply=True)
                print("Athena cybersecurity role install:", outcome)
            elif isinstance(result, dict) and result.get("action") == "install_bundle":
                from .addon_install import execute_addon_plan
                outcome = execute_addon_plan(result["addons"], result["packages"])
                print("Authorized independent addons installation:", outcome)
            else:
                if isinstance(result, dict) and result.get("action") == "upgrade_packages":
                    from .package_inventory import pacman_upgrade_command
                    planned = pacman_upgrade_command(result["packages"])
                    print("Authorized full system upgrade (ALL available system updates):",
                          " ".join(planned))
                else:
                    planned = command(profile, result)
                    print("Authorized installation of packages not installed yet:", " ".join(planned))
                execute(planned, apply=True)
        except (OSError,RuntimeError,ValueError,__import__("subprocess").CalledProcessError) as exc:
            print(f"Installation failed: {exc}",file=sys.stderr)
            return 1
        finally:
            # Always verify the host state after an APPLY attempt, including
            # failed or partially completed transactions. Read-only checks;
            # never claim a repository is configured merely because selected.
            if result:
                try:
                    from .post_install_doctor import report, print_report
                    saved = read_settings()
                    selected = (
                        result if isinstance(result, list) else
                        result.get("packages", saved.selected)
                    )
                    if not isinstance(selected, (list, tuple)):
                        selected = saved.selected
                    post_verify = (result.get("post_verify", True)
                                   if isinstance(result, dict) else True)
                    if post_verify:
                        print_report(report(
                            selected_packages=selected,
                            repository_enabled=(
                                result.get("repo_setup_enabled", saved.repo_setup_enabled)
                                if isinstance(result, dict) else saved.repo_setup_enabled),
                            repository_sources=(
                                result.get("repo_sources", saved.repo_sources)
                                if isinstance(result, dict) else saved.repo_sources),
                            configure_flatpak=(
                                result.get("configure_flatpak", saved.configure_flatpak)
                                if isinstance(result, dict) else saved.configure_flatpak),
                            nix_scope=(
                                result.get("nix_scope", saved.nix_scope)
                                if isinstance(result, dict) else saved.nix_scope),
                        ))
                except Exception as doctor_exc:
                    print(f"Post-install doctor could not complete: {doctor_exc}",
                          file=sys.stderr)
    return 0

if __name__=="__main__":
    raise SystemExit(main())
