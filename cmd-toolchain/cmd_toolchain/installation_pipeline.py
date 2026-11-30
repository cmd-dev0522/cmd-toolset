"""Unified explicit-install transaction for CLI and the Textual TUI.

Installation of Athena roles transparently provisions Athena and BlackArch,
then cyber-toolkit, and then the selected roles. No side effects from preview.
All operations remain interactive/confirmed and use one common implementation.
"""
from __future__ import annotations

from .addon_install import ADDONS, execute_addon_plan, plan_addons
from .cyber_roles import check_roles, install_roles, plan_roles
from .install import command, execute
from .os_detect import current
from .package_inventory import available_sync_packages, classify, installed_packages
from .repository_runtime import action_plan as plan_repository_actions, apply_actions as apply_repository_actions, apply_post_packages


def selection_plan(packages=(), addons=(), roles=(), *, engines=(),
                   kali_tools=(), allow_source=False, inventory=None,
                   repository_packages=None, repo_setup_enabled=False,
                   repo_sources=(), configure_flatpak=False,
                   nix_scope="single-user"):
    """One read-only plan for TUI F5 and CLI install-selected.

    Defer unavailable optional components instead of blocking unrelated work.
    Never auto-start engines, reassign sockets, or skip interactive AUR review.
    """
    from .container_selection import plan_engines
    if not isinstance(packages, (tuple, list)):
        raise ValueError("Packages must be a list")
    if not isinstance(addons, (tuple, list)) or (
        len(set(addons)) != len(addons)
        or any(item not in ADDONS for item in addons)
    ):
        raise ValueError("Invalid container addon selection")
    roles = check_roles(list(roles))
    repo_plan = plan_repository_actions(
        repo_sources, enabled=repo_setup_enabled,
        configure_flatpak=configure_flatpak, nix_scope=nix_scope)
    known = installed_packages() if inventory is None else inventory
    engine_plan = plan_engines(engines, installed=known)
    packages = list(dict.fromkeys(
        [*packages, *engine_plan["pacman"], *repo_plan["native_packages"]]
    ))
    if len(packages) > 500:
        raise ValueError("Too many selected packages (maximum 500)")
    batches = [packages[i:i+48] for i in range(0, len(packages), 48)]
    for batch in batches:
        command(current(), batch)
    from .package_inventory import PackagePlan
    results = [classify(batch, known) for batch in batches]
    packaged = PackagePlan(
        [pkg for group in results for pkg in group.missing],
        {key: value for group in results for key, value in group.installed.items()}
    )
    # A valid package name is not proof that pacman can resolve it. Consult
    # only the already-configured local sync DB; never run -Sy or AUR commands
    # during a preview. Installed foreign packages need no new install.
    native_deferred = {}
    if packaged.missing and current().provider == "pacman":
        available = (available_sync_packages() if repository_packages is None
                     else set(repository_packages))
        ready = []
        for name in packaged.missing:
            if available is None:
                native_deferred["pacman:" + name] = (
                    "Pacman sync database unavailable; cannot verify package. "
                    "No unverified package will be installed."
                )
            elif name not in available:
                native_deferred["pacman:" + name] = (
                    "Not found in enabled pacman repositories. "
                    "AUR/Flatpak needs a separate reviewed installer."
                )
            else:
                ready.append(name)
        packaged = PackagePlan(ready, packaged.installed)
    addon_plan = plan_addons(list(addons), inventory=known)
    role_plan = plan_roles(roles) if roles else None
    from .kali_purple import plan as kali_plan
    purple = kali_plan(kali_tools, installed=known)
    if not allow_source:
        source_actions = [action for action in purple["actions"]
                          if action["provider"] == "source"]
        if source_actions:
            for action in source_actions:
                purple["deferred"][action["tool"]] = (
                    "Pinned source recipe available; explicit review is required "
                    "before running third-party Python build code."
                )
            purple["actions"] = [action for action in purple["actions"]
                                 if action["provider"] != "source"]
            purple["ready"] = [x for x in purple["ready"]
                               if x not in {a["tool"] for a in source_actions}]
            purple["action_count"] = len(purple["actions"])
            purple["can_apply"] = bool(purple["actions"])
    ready_addons = [name for name in addons if name not in addon_plan.blocked]
    deferred = dict(engine_plan["deferred"])
    deferred.update(native_deferred)
    deferred.update(repo_plan["deferred"])
    deferred.update(addon_plan.blocked)
    deferred.update({"kali:" + tool: reason
                     for tool, reason in purple["deferred"].items()})
    blockers = role_plan["blockers"] if role_plan else []
    actionable_addons = bool(
        addon_plan.pacman or addon_plan.aur or addon_plan.compose
    )
    runnable = bool(packaged.missing or roles or actionable_addons
                    or purple["actions"] or repo_plan["actions"] or engine_plan["aur"])
    return {
        "packages": packages,
        "packages_not_installed": packaged.missing,
        "packages_deferred": native_deferred,
        "packages_already_installed": packaged.installed,
        "repository_plan": repo_plan,
        "engines": engine_plan["selected"],
        "engine_plan": engine_plan,
        "addons": list(addons),
        "ready_addons": ready_addons,
        "deferred": deferred,
        "addon_plan": addon_plan.to_dict(),
        "kali_purple_tools": list(kali_tools),
        "kali_purple": purple,
        "athena_roles": roles,
        "athena": role_plan,
        "blockers": blockers,
        "can_apply": runnable and not blockers,
        "executed": False,
        "install_order": (
            (["explicitly confirmed repository setup and full Arch sync/upgrade"]
             if repo_plan["requires_full_upgrade"] else []) +
            (["verified Athena + BlackArch repository setup",
              "full Arch pacman upgrade and cyber-toolkit",
              "selected Athena cyber roles"] if roles else [])
        ) + (["native packages and selected Docker/Podman engines"]
             if packaged.missing else []) + (
            ["Kiri AUR package: interactive PKGBUILD review"] if engine_plan["aur"] else []
        ) + (
            ["ready independent container addons"] if actionable_addons else []
        ) + (["selected Kali Purple packages/source recipes"]
             if purple["actions"] else []) + (
            ["post-package Flathub/Nix integration"]
            if any(a["id"] in {"flathub", "nix_daemon"}
                   for a in repo_plan["actions"]) else []),
        "requires_explicit_apply": True,
    }


def install_selection(packages=(), addons=(), roles=(), *, engines=(),
                      kali_tools=(), allow_source=False, apply=False, inventory=None,
                      repo_setup_enabled=False, repo_sources=(),
                      configure_flatpak=False, nix_scope="single-user"):
    preview = selection_plan(packages, addons, roles, engines=engines,
                             kali_tools=kali_tools, allow_source=allow_source,
                             inventory=inventory,
                             repo_setup_enabled=repo_setup_enabled,
                             repo_sources=repo_sources,
                             configure_flatpak=configure_flatpak,
                             nix_scope=nix_scope)
    if not apply:
        return preview
    if not preview["can_apply"]:
        raise RuntimeError(
            "No runnable installation actions: "
            + "; ".join(preview["blockers"]
                        or [f"{name}: {why}" for name, why in
                            preview["deferred"].items()]
                        or ["Everything selected is installed"])
        )
    results = {}
    repo_plan = preview["repository_plan"]
    if repo_plan["actions"]:
        results["repositories"] = apply_repository_actions(repo_plan)
        if repo_plan["requires_full_upgrade"]:
            # Sync and upgrade the complete system after changing pacman repos.
            # Only run after the repo actions were expressly shown in APPLY.
            results["repository_full_upgrade"] = execute(
                ["sudo", "pacman", "-Syu"], apply=True)
            # A previously unknown package may be provided by the newly added
            # repository. Do not reuse the stale pre-repository package list.
            preview = selection_plan(
                packages, addons, roles, engines=engines, kali_tools=kali_tools,
                allow_source=allow_source, inventory=None,
                repo_setup_enabled=repo_setup_enabled, repo_sources=repo_sources,
                configure_flatpak=configure_flatpak, nix_scope=nix_scope)
    if preview["athena_roles"]:
        results["athena"] = install_roles(preview["athena_roles"], apply=True)
    if preview["packages_not_installed"]:
        results["packages"] = [
            execute(command(current(), preview["packages_not_installed"][i:i+48]),
                    apply=True)
            for i in range(0, len(preview["packages_not_installed"]), 48)
        ]
    if preview["engine_plan"]["aur_commands"]:
        from .container_selection import install_kiri_aur
        results["engine_aur"] = [
            install_kiri_aur(argv) for argv in preview["engine_plan"]["aur_commands"]
        ]
    if preview["kali_purple"]["actions"]:
        from .kali_purple import install as kali_install
        results["kali_purple"] = kali_install(
            kali_tools, apply=True, allow_source=allow_source)
    if repo_plan["actions"]:
        results["repository_post_packages"] = apply_post_packages(repo_plan)
    if preview["ready_addons"]:
        # Deferred components must not reach the executor. Re-preflight
        # requirements at execution time to protect against stale plans.
        results["addons"] = execute_addon_plan(preview["ready_addons"], [])
    return {**preview, "executed": True, "results": results}
