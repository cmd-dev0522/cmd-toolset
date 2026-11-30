#!/usr/bin/env python3
"""CMD Toolset: one CLI with automatically selected OS-specific extensions."""
import argparse
import json
import shutil
from . import __version__
from .os_detect import current
from .extensions import describe, load
from .repositories import inventory, validate
from .install import command, execute
from .container_engines import (
    MODES, read_config, mode_plan, mode_status, write_config, execute_host,
)

def main(argv=None):
    try:
        profile = current()
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from None
    extension = load(profile)
    parser = argparse.ArgumentParser(prog="cmd-toolset-cli", description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("doctor", "detect", "repos", "extensions", "version", "release"):
        sub.add_parser(action)
    install = sub.add_parser("install")
    install.add_argument("packages", nargs="+")
    install.add_argument("--provider", choices=("pacman", "nix"))
    install.add_argument("--apply", action="store_true")
    install.add_argument("--upgrade-system", action="store_true",
                         help="Arch only: run full pacman -Syu, upgrading installed software safely")
    packages_parser = sub.add_parser("packages", help="Inspect locally installed / not installed package status")
    package_sub = packages_parser.add_subparsers(dest="package_action", required=True)
    check_local = package_sub.add_parser("status")
    check_local.add_argument("packages", nargs="+")
    engine = sub.add_parser("engines", help="Kiri / Docker / Podman coexistence")
    engines = engine.add_subparsers(dest="engine_action", required=True)
    engines.add_parser("modes")
    engines.add_parser("doctor")
    engines.add_parser("docker-access", help="Diagnose Docker daemon/group access and print safe recovery commands")
    engines.add_parser("kiri-access", help="Diagnose Kiri service/group access and print safe recovery commands")
    plan = engines.add_parser("plan")
    plan.add_argument("mode", nargs="?")
    change = engines.add_parser("set")
    change.add_argument("mode")
    route = engines.add_parser("run")
    route.add_argument("--engine", choices=("docker", "podman", "kiri", "docker-api"), required=True)
    route.add_argument("--dry-run", action="store_true")
    route.add_argument("args", nargs=argparse.REMAINDER)
    addon_parser = sub.add_parser("addons", help="Inspect independent Incus/VMware/Distrobox/Dockhand options")
    addon_actions = addon_parser.add_subparsers(dest="addon_action", required=True)
    for action in ("status", "plan"):
        item = addon_actions.add_parser(action, help="Read-only addon selection and installation prerequisites")
        item.add_argument("--addon", action="append", choices=("incus", "distrobox", "vmware", "dockhand"))
    setup_parser = sub.add_parser("repo-setup", help="Review and configure saved repositories")
    setup_actions = setup_parser.add_subparsers(dest="setup_action", required=True)
    setup_actions.add_parser("status", help="Show saved selection and readiness")
    setup_actions.add_parser("plan", help="Print guarded configuration plan")
    choose_repo = setup_actions.add_parser("select", help="Save repository choices (no system changes)")
    from .repository_setup import sources_for
    choose_repo.add_argument("sources", nargs="*", choices=None)
    choose_repo.add_argument("--disable", action="store_true")
    choose_repo.add_argument("--flatpak", action="store_true")
    choose_repo.add_argument("--nix-scope", choices=("single-user", "multi-user"), default="single-user")
    setup_apply = setup_actions.add_parser("apply", help="Apply saved repository selections")
    setup_apply.add_argument("--apply", action="store_true")
    setup_apply.add_argument("--confirm", choices=("APPLY",))
    catalog_parser = sub.add_parser("catalog", help="List curated catalog with stable stage numbers")
    catalog_actions = catalog_parser.add_subparsers(dest="catalog_action", required=True)
    catalog_list = catalog_actions.add_parser("list")
    catalog_list.add_argument("--group", choices=("cli", "development", "system", "apps", "media", "games", "server", "security"))
    catalog_list.add_argument("--stage", type=int)
    roles_parser = sub.add_parser("roles", help="Athena cybersecurity roles (opt-in, system changes require --apply)")
    roles_actions = roles_parser.add_subparsers(dest="role_action", required=True)
    roles_actions.add_parser("list", help="List all 12 official Athena roles")
    roles_actions.add_parser("status", help="Show saved roles and upstream prerequisites")
    roles_plan = roles_actions.add_parser("plan", help="Preview role installation, never change repos")
    roles_plan.add_argument("roles", nargs="*")
    roles_apply = roles_actions.add_parser("install", help="Explicitly install roles only if upstream is ready")
    roles_apply.add_argument("roles", nargs="*")
    roles_apply.add_argument("--apply", action="store_true", help="Authorize signed repo bootstrap and cyber-toolkit installation")
    roles_apply.add_argument("--confirm", choices=("APPLY",), help="Required alongside --apply for host repository/system changes")
    selected_parser = sub.add_parser(
        "install-selected",
        help="Plan/install SAVED package, container-addon, Athena role selections"
    )
    selected_parser.add_argument(
        "--apply", action="store_true",
        help="Authorize shared install workflow (including optional repo bootstrap and system upgrade)"
    )
    selected_parser.add_argument("--confirm", choices=("APPLY",), help="Type APPLY when authorizing system modifications")
    selected_parser.add_argument("--review-sources", action="store_true",
                                 help="Explicitly approve pinned Python source builds")
    kali_parser = sub.add_parser(
        "kali", help="Kali Purple inventory / reviewed Arch, BlackArch, Chaotic, Nix, source fallback"
    )
    kali_actions = kali_parser.add_subparsers(dest="kali_action", required=True)
    listing = kali_actions.add_parser("list", help="List 141 Kali Purple tool targets")
    listing.add_argument("--group", choices=("identify","protect","detect","respond",
                                              "recover","forensics","featured"))
    listing.add_argument("--source", choices=("arch","blackarch","chaotic",
                                               "nix","unverified"))
    kali_actions.add_parser("status", help="Show saved tool choices")
    planned = kali_actions.add_parser("plan", help="Read-only source-resolution plan")
    planned.add_argument("tools", nargs="*")
    select = kali_actions.add_parser("select", help="Save Kali Purple tool selections")
    select.add_argument("tools", nargs="+")
    select.add_argument("--remove", action="store_true",
                        help="Remove specified selections without affecting other tools")
    apply_kali = kali_actions.add_parser("install", help="Guarded provider/source install")
    apply_kali.add_argument("tools", nargs="*")
    apply_kali.add_argument("--apply", action="store_true")
    apply_kali.add_argument("--confirm", choices=("APPLY",))
    apply_kali.add_argument("--review-sources", action="store_true",
                            help="Permit pinned Python Git source builds in a private venv")
    remove = kali_actions.add_parser("uninstall",
                                     help="Remove a managed per-user source build only")
    remove.add_argument("tool")
    remove.add_argument("--apply", action="store_true")
    remove.add_argument("--confirm", choices=("APPLY",))
    from .skill_manager import register as register_skills
    register_skills(sub.add_parser("skills", help="Discover, stage and install pinned agent skills"))
    alias_parser = sub.add_parser("aliases", help="Manage per-user prefix and direct-alias commands")
    alias_sub = alias_parser.add_subparsers(dest="alias_action", required=True)
    alias_sub.add_parser("status", help="Show saved aliases and whether commands resolve")
    alias_sub.add_parser("sync", help="Register aliases from the saved TUI selection")
    check = sub.add_parser("repo-check")
    check.add_argument("repository")
    if extension is not None:
        extension.register(sub)

    args = parser.parse_args(argv)
    if args.action == "version":
        print(__version__)
        return
    if args.action == "release":
        from pathlib import Path
        release = Path(__file__).resolve().parents[2]
        marker = release / ".ready"
        print(json.dumps({"version": __version__, "commit": marker.read_text().strip() if marker.is_file() else None,
                          "path": str(release), "shared_installation": release.is_relative_to(Path("/opt/cmd-toolset/releases"))}, indent=2))
        return
    try:
        if args.action == "skills":
            from .skill_manager import run as run_skills
            result = run_skills(args)
        elif args.action == "engines":
            state = read_config()
            active = state["mode"]
            if args.engine_action == "modes":
                result = {
                    "configured": state["configured"], "mode": active,
                    "modes": {name: mode_plan(name) for name in MODES},
                }
            elif args.engine_action == "doctor":
                result = {"saved_config": state, **mode_status(active)}
            elif args.engine_action == "docker-access":
                from .container_engines import docker_access_plan
                result = docker_access_plan()
            elif args.engine_action == "kiri-access":
                from .container_engines import kiri_access_plan
                result = kiri_access_plan()
            elif args.engine_action == "plan":
                result = mode_status(args.mode or active)
            elif args.engine_action == "set":
                result = write_config(args.mode)
            elif args.engine_action == "run":
                engine_args = list(args.args)
                if engine_args and engine_args[0] == "--":
                    engine_args.pop(0)
                result = execute_host(
                    active, args.engine, engine_args,
                    dry_run=args.dry_run,
                )
            else:
                raise ValueError("Unknown engines action")
        elif args.action == "addons":
            from .addon_install import plan_addons
            from .tui_model import read_settings
            from .package_inventory import installed_packages
            selected = args.addon if args.addon else read_settings().container_addons
            result = {
                "source": "saved per-user selections and local prerequisites",
                "executed": False,
                **plan_addons(selected, inventory=installed_packages()).to_dict(),
            }
        elif args.action == "repo-setup":
            from .repository_setup import plan
            from .repository_runtime import action_plan
            from .tui_model import read_settings
            saved = read_settings()
            if args.setup_action == "select":
                from .tui_model import save_settings
                allowed = dict(sources_for(profile, extension))
                if any(x not in allowed for x in args.sources):
                    raise ValueError("Unsupported repository selection: " + ", ".join(x for x in args.sources if x not in allowed))
                saved.repo_sources = list(dict.fromkeys(args.sources))
                saved.repo_setup_enabled = not args.disable
                saved.configure_flatpak = args.flatpak
                saved.nix_scope = args.nix_scope
                save_settings(saved)
                result = plan(saved.repo_sources, enabled=saved.repo_setup_enabled,
                              configure_flatpak=saved.configure_flatpak, nix_scope=saved.nix_scope)
            elif args.setup_action == "apply":
                if not (args.apply and args.confirm == "APPLY"):
                    raise ValueError("Repository changes require --apply --confirm APPLY")
                from .installation_pipeline import install_selection
                result = install_selection(
                    [], [], [], apply=True,
                    repo_setup_enabled=saved.repo_setup_enabled,
                    repo_sources=saved.repo_sources,
                    configure_flatpak=saved.configure_flatpak,
                    nix_scope=saved.nix_scope)
                from .post_install_doctor import report
                result["doctor"] = report(repository_enabled=saved.repo_setup_enabled,
                    repository_sources=saved.repo_sources,
                    configure_flatpak=saved.configure_flatpak,
                    nix_scope=saved.nix_scope)
            else:
                result = plan(saved.repo_sources, enabled=saved.repo_setup_enabled,
                              configure_flatpak=saved.configure_flatpak, nix_scope=saved.nix_scope)
                result["execution_plan"] = action_plan(
                    saved.repo_sources, enabled=saved.repo_setup_enabled,
                    configure_flatpak=saved.configure_flatpak,
                    nix_scope=saved.nix_scope)
        elif args.action == "catalog":
            from pathlib import Path
            from .catalog_registry import load_records, load_server_records, GROUPS
            root = Path(__file__).resolve().parents[2]
            rows = (load_server_records(root)
                    if args.group == "server" else load_records(root))
            if args.group and args.group != "server":
                rows = [x for x in rows if x.group == args.group]
            if args.stage is not None:
                rows = [x for x in rows if x.stage_number == args.stage]
            result = {"catalog": "curated apps", "groups": dict(GROUPS),
                      "count": len(rows), "records": [vars(x) for x in rows],
                      "repository_managers": ["nix"]}
        elif args.action == "roles":
            from .cyber_roles import inventory, install_roles, plan_roles
            from .tui_model import read_settings
            saved = read_settings().athena_roles
            if args.role_action in ("list", "status"):
                result = inventory(saved)
            elif args.role_action == "plan":
                result = plan_roles(args.roles or saved)
            else:
                if args.apply and args.confirm != "APPLY":
                    raise ValueError("Explicit host changes require --apply --confirm APPLY")
                result = install_roles(args.roles or saved, apply=args.apply)
        elif args.action == "install-selected":
            from .tui_model import read_settings
            from .installation_pipeline import install_selection
            saved = read_settings()
            if args.apply and args.confirm != "APPLY":
                raise ValueError("Explicit installation requires --apply --confirm APPLY")
            result = install_selection(
                saved.selected, saved.container_addons, saved.athena_roles,
                engines=saved.container_engines,
                kali_tools=saved.kali_purple_tools,
                allow_source=args.review_sources,
                repo_setup_enabled=saved.repo_setup_enabled,
                repo_sources=saved.repo_sources,
                configure_flatpak=saved.configure_flatpak,
                nix_scope=saved.nix_scope,
                apply=args.apply,
            )
            if args.apply:
                from .post_install_doctor import report
                result["doctor"] = report(
                    selected_packages=saved.selected,
                    repository_enabled=saved.repo_setup_enabled,
                    repository_sources=saved.repo_sources,
                    configure_flatpak=saved.configure_flatpak,
                    nix_scope=saved.nix_scope)
        elif args.action == "kali":
            from .kali_purple import (inventory as kali_inventory,
                                      plan as kali_plan, install as kali_install,
                                      uninstall as kali_uninstall,
                                      validate_selection)
            from .tui_model import read_settings, save_settings
            if args.kali_action == "list":
                result = kali_inventory(group=args.group, source=args.source)
            elif args.kali_action == "status":
                saved = read_settings()
                result = {"selected": saved.kali_purple_tools,
                          "plan": kali_plan(saved.kali_purple_tools),
                          "executed": False}
            elif args.kali_action == "select":
                validated = validate_selection(args.tools)
                saved = read_settings()
                if args.remove:
                    saved.kali_purple_tools = [
                        t for t in saved.kali_purple_tools if t not in validated
                    ]
                else:
                    saved.kali_purple_tools = list(dict.fromkeys(
                        [*saved.kali_purple_tools, *validated]
                    ))
                save_settings(saved)
                result = {"saved": True, "selected": saved.kali_purple_tools,
                          "executed": False}
            elif args.kali_action == "plan":
                saved = read_settings()
                result = kali_plan(args.tools or saved.kali_purple_tools)
            elif args.kali_action == "install":
                saved = read_settings()
                if args.apply and args.confirm != "APPLY":
                    raise ValueError("Kali installation requires --apply --confirm APPLY")
                result = kali_install(
                    args.tools or saved.kali_purple_tools,
                    apply=args.apply, allow_source=args.review_sources
                )
            elif args.kali_action == "uninstall":
                if args.apply and args.confirm != "APPLY":
                    raise ValueError("Source uninstall requires --apply --confirm APPLY")
                result = kali_uninstall(args.tool, apply=args.apply)
            else:
                raise ValueError("Invalid Kali Purple command")
        elif args.action == "aliases":
            from .command_aliases import CommandAliasRegistrar
            from .tui_model import read_settings
            settings = read_settings()
            registrar = CommandAliasRegistrar()
            if args.alias_action == "sync":
                result = {"created_or_verified": registrar.sync(settings), **registrar.status(settings)}
            else:
                result = registrar.status(settings)
        elif args.action == "detect":
            result = vars(profile)
        elif args.action == "extensions":
            result = describe(profile, extension)
        elif args.action == "repos":
            result = {"os": vars(profile), "repositories": inventory(profile)}
        elif args.action == "repo-check":
            result = vars(validate(profile, args.repository))
        elif args.action == "doctor":
            from .tui_model import read_settings
            from .post_install_doctor import report
            from .container_engines import docker_access_plan
            saved = read_settings()
            result = {
                "docker_access": docker_access_plan(),
                "os": vars(profile),
                "headless": True,
                "tools": {
                    x: shutil.which(x) is not None
                    for x in ("git", "nix", "pixi", "mise", "atuin", "pacman", "docker")
                },
                "os_extension": extension.doctor(profile) if extension else None,
                "repository_and_package_checks": report(
                    selected_packages=saved.selected,
                    repository_enabled=saved.repo_setup_enabled,
                    repository_sources=saved.repo_sources,
                    configure_flatpak=saved.configure_flatpak,
                    nix_scope=saved.nix_scope),
            }
        elif args.action == "packages":
            from .package_inventory import installed_packages, classify
            result = {"source": "local pacman database; no remote update check",
                      **classify(args.packages, installed_packages()).as_dict()}
        elif args.action == "install":
            from .package_inventory import installed_packages, classify, pacman_upgrade_command
            installed = classify(args.packages, installed_packages())
            if args.upgrade_system:
                if profile.family != "arch" or args.provider not in (None, "pacman"):
                    raise ValueError("--upgrade-system requires the Arch pacman provider")
                argv = pacman_upgrade_command(args.packages)
            else:
                argv = command(profile, args.packages, args.provider)
            result = execute(argv, apply=args.apply)
            result["local_inventory"] = installed.as_dict()
            result["upgrade_scope"] = (
                "full Arch system upgrade; all available updates, not only selected packages"
                if args.upgrade_system else "selected packages; same-version installs skipped with --needed"
            )
        elif extension is not None:
            result = extension.run(args, profile)
        else:
            raise ValueError("No OS extension handles this command")
        print(json.dumps(result, indent=2))
    except (OSError, RuntimeError, ValueError, __import__("subprocess").CalledProcessError) as error:
        parser.exit(1, f"Error: {error}\n")

if __name__ == "__main__":
    main()
