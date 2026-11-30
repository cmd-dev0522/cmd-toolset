"""Explicitly authorized repository provisioning for CMD Toolset.

No host mutations are triggered by the TUI, saving settings or previewing.
Only an installation explicitly confirmed with APPLY can call apply_actions.
"""
# -*- coding: utf-8 -*-
from __future__ import annotations

import datetime
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from .repository_setup import validate, pacman_sections
from .athena_provision import prepare_bootstrap, install_repositories, sections

CONF = Path("/etc/pacman.conf")
CHAOTIC_ID = "3056513887B78AEB"
CHAOTIC_KEYRING = "https://cdn-mirror.chaotic.cx/chaotic-aur/chaotic-keyring.pkg.tar.zst"
CHAOTIC_MIRRORS = "https://cdn-mirror.chaotic.cx/chaotic-aur/chaotic-mirrorlist.pkg.tar.zst"
FLATHUB = "https://flathub.org/repo/flathub.flatpakrepo"

LABELS = {
    "chaotic_aur": "Chaotic-AUR signed binary repository",
    "athena_blackarch": "Athena + BlackArch signed repositories (pinned upstream bootstrap)",
    "garuda": "Garuda search-only repository, never used in ordinary upgrades",
    "paru": "Paru AUR helper",
    "yay": "Yay AUR helper",
    "flatpak": "Flatpak / Flathub user remote",
    "nix": "Nix package manager / daemon",
}


def action_plan(selected=(), *, enabled=False, configure_flatpak=False,
                nix_scope="single-user", repo_sections=None, which=shutil.which,
                runner=subprocess.run, profile=None, extension=None):
    """Report supported actions before ANY root or network operations."""
    selected = list(selected)
    validate(selected, enabled, configure_flatpak, nix_scope)
    active = set(repo_sections if repo_sections is not None else pacman_sections())
    actions, deferred, packages = [], {}, []
    if not enabled:
        return {"enabled": False, "actions": [], "deferred": {},
                "native_packages": [], "requires_full_upgrade": False}
    if "chaotic_aur" in selected and "chaotic-aur" not in active:
        actions.append({"id": "chaotic_aur", "label": LABELS["chaotic_aur"]})
    if "garuda" in selected:
        from .os_detect import current
        from .extensions import load
        from .repository_setup import sources_for
        profile = profile or current()
        extension = extension or load(profile)
        if "garuda" not in dict(sources_for(profile, extension)):
            deferred["repository:garuda"] = "Garuda requires the CachyOS extension."
    if "garuda" in selected and "garuda" not in active and "repository:garuda" not in deferred:
        if "chaotic_aur" in selected or "chaotic-aur" in active:
            actions.append({"id": "garuda", "label": LABELS["garuda"]})
        else:
            deferred["repository:garuda"] = (
                "Garuda search-only setup needs Chaotic-AUR mirrorlist.")
    if "athena_blackarch" in selected and not {"athena", "blackarch"} <= active:
        actions.append({"id": "athena_blackarch",
                        "label": LABELS["athena_blackarch"]})
    for name in ("paru", "yay", "flatpak"):
        if name in selected and not which(name):
            packages.append(name)
    if "nix" in selected:
        if nix_scope == "multi-user":
            if not which("nix"):
                packages.append("nix")
            daemon_active = False
            if which("nix") and which("systemctl"):
                try:
                    check = runner(["systemctl", "is-active", "nix-daemon.socket"],
                                   check=False, text=True, capture_output=True,
                                   timeout=8)
                    daemon_active = check.returncode == 0 and check.stdout.strip() == "active"
                except (OSError, subprocess.TimeoutExpired):
                    pass
            if not daemon_active:
                actions.append({"id": "nix_daemon",
                                "label": "Enable the Nix daemon socket (system service)"})
        elif not which("nix"):
            deferred["repository:nix"] = (
                "Single-user Nix installation requires a separate reviewed installer; "
                "the Arch nix package is configured for a daemon.")
    if "flatpak" in selected and configure_flatpak:
        flathub_ready = False
        if which("flatpak"):
            try:
                check = runner(["flatpak", "remotes", "--user", "--columns=name"],
                               check=False, text=True, capture_output=True,
                               timeout=8)
                flathub_ready = (check.returncode == 0 and
                                 "flathub" in check.stdout.splitlines())
            except (OSError, subprocess.TimeoutExpired):
                pass
        if not flathub_ready:
            actions.append({"id": "flathub",
                            "label": "Configure Flathub remote for current user"})
    requires_upgrade = any(a["id"] in
                           {"chaotic_aur", "garuda", "athena_blackarch"}
                           for a in actions)
    return {"enabled": True, "actions": actions, "deferred": deferred,
            "native_packages": packages,
            "requires_full_upgrade": requires_upgrade}


def _run(argv, *, capture=False, input=None):
    options = {"check": True, "text": True}
    if capture:
        options["capture_output"] = True
    if input is not None:
        options["input"] = input
    return subprocess.run(argv, **options)


def _backup_conf(run, conf):
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = f"{conf}.cmd-toolset-{stamp}.bak"
    run(["sudo", "cp", "-a", "--", str(conf), backup])
    return backup


def _add_chaotic(run, conf):
    if "chaotic-aur" in sections(conf):
        return None
    run(["sudo", "pacman-key", "--recv-key", CHAOTIC_ID,
         "--keyserver", "keyserver.ubuntu.com"])
    fingerprint = run(["sudo", "pacman-key", "--finger", CHAOTIC_ID], capture=True)
    # Check the official signing key's long ID before explicitly trusting it.
    if CHAOTIC_ID not in re.sub(r"\s+", "", fingerprint.stdout).upper():
        raise RuntimeError("Chaotic signing key fingerprint inspection did not match")
    run(["sudo", "pacman-key", "--lsign-key", CHAOTIC_ID])
    run(["sudo", "pacman", "-U", CHAOTIC_KEYRING])
    run(["sudo", "pacman", "-U", CHAOTIC_MIRRORS])
    if not Path("/etc/pacman.d/chaotic-mirrorlist").is_file():
        raise RuntimeError("Chaotic mirrorlist package did not create its mirrorlist")
    backup = _backup_conf(run, conf)
    run(["sudo", "tee", "-a", str(conf)],
        input="\n# CMD Toolset: signed Chaotic-AUR\n[chaotic-aur]\n"
              "Include = /etc/pacman.d/chaotic-mirrorlist\n")
    return backup


def _add_garuda(run, conf):
    if "garuda" in sections(conf):
        return None
    if "chaotic-aur" not in sections(conf):
        raise RuntimeError("Chaotic-AUR must be configured before Garuda")
    if not Path("/etc/pacman.d/chaotic-mirrorlist").is_file():
        raise RuntimeError("Cannot find the verified Chaotic mirrorlist for Garuda")
    original = conf.read_text(encoding="utf-8")
    # This restricted repository is searched/synced, never a default install
    # or upgrade source. Place after CachyOS/Arch but before Chaotic-AUR.
    marker = re.compile(r"(?m)^\[chaotic-aur\]\s*$")
    replacement = ("# CMD Toolset: Garuda search-only (no automatic install)\n"
                   "[garuda]\nUsage = Sync Search\n"
                   "Include = /etc/pacman.d/chaotic-mirrorlist\n\n"
                   "[chaotic-aur]")
    modified, count = marker.subn(lambda _: replacement, original, count=1)
    if count != 1:
        raise RuntimeError("Could not safely locate [chaotic-aur] for Garuda insertion")
    backup = _backup_conf(run, conf)
    with tempfile.TemporaryDirectory(prefix="cmd-garuda-conf-") as td:
        path = Path(td) / "pacman.conf"
        path.write_text(modified, encoding="utf-8")
        run(["sudo", "install", "-m", "0644", "--", str(path), str(conf)])
    return backup


def apply_actions(plan, *, run=_run, conf=CONF):
    """Apply only supported actions that appeared in the approved review.

    Caller must perform a full system upgrade after enabling new repositories
    and BEFORE installing packages from the newly configured repositories.
    """
    if not plan["enabled"]:
        return {"executed": False, "actions": [], "backups": []}
    action_ids = [item["id"] for item in plan["actions"]]
    prepared = None
    if "garuda" in action_ids:
        from .os_detect import current
        from .extensions import load
        profile = current()
        if profile.variant != "cachyos" or load(profile) is None:
            raise ValueError("Garuda requires the CachyOS extension")
    if "athena_blackarch" in action_ids:
        needed = {"athena", "blackarch"} - sections(conf)
        prepared = prepare_bootstrap(needed)  # verify every upstream byte first
    outcomes, backups = [], []
    for key in action_ids:
        if key == "chaotic_aur":
            backup = _add_chaotic(run, conf)
            if backup:
                backups.append(backup)
        elif key == "garuda":
            backup = _add_garuda(run, conf)
            if backup:
                backups.append(backup)
        elif key == "athena_blackarch":
            result = install_repositories(prepared=prepared, run=run, conf=conf)
            if result["backup"]:
                backups.append(result["backup"])
        elif key == "nix_daemon":
            # Called only after native packages have been installed by caller.
            continue
        elif key == "flathub":
            # Called after native packages are installed; no root required.
            continue
        else:
            raise ValueError("Unsupported repository action: " + key)
        outcomes.append(key)
    return {"executed": bool(outcomes), "actions": outcomes, "backups": backups}


def apply_post_packages(plan, *, run=_run):
    """Finish provider setup after pacman packages are available."""
    done = []
    keys = {item["id"] for item in plan["actions"]}
    if "flathub" in keys:
        run(["flatpak", "remote-add", "--user", "--if-not-exists",
             "flathub", FLATHUB])
        done.append("flathub")
    if "nix_daemon" in keys:
        run(["sudo", "systemctl", "enable", "--now", "nix-daemon.socket"])
        done.append("nix_daemon")
    return done
