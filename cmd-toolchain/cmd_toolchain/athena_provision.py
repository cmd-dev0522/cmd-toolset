"""Explicitly confirmed Athena + BlackArch repository bootstrap for Arch Linux.

Auto-provisioning is *part of* approved role installation, never part of
selecting a checkbox or saving preferences.

Official upstream references:
  https://athenaos.org/en/configuration/repositories/
  https://athenaos.org/en/getting-started/download/
  https://blackarch.org/downloads.html
The published BlackArch strap checksum is SHA-1. Until BlackArch publishes a
modern authenticated checksum, this module FAILS CLOSED when that pinned
upstream version changes. Never execute a directly piped download.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.parse import urlparse
from urllib.request import urlopen

ATHENA_KEY = "A3F78B994C2171D5"
ATHENA_FINGERPRINT = "5A34EB551197A065F8A401AFA3F78B994C2171D5"
ATHENA_MIRRORLIST = (
    "https://raw.githubusercontent.com/Athena-OS/athena/main/"
    "src/os-specific/system/athena-mirrorlist/athena-mirrorlist"
)
BLACKARCH_SCRIPT = "https://blackarch.org/strap.sh"
# Upstream https://blackarch.org/downloads.html published this digest
# as of 2026-11-21. A changed script requires re-review and a new release.
BLACKARCH_STRAP_SHA1 = "d338a4bb95d9e09f97508da68ac9e17d963b85f6"
PACMAN_CONF = Path("/etc/pacman.conf")
MIRROR_DEST = "/etc/pacman.d/athena-mirrorlist"
ATHENA_SECTION = (
    "\n# Added by CMD Toolset (Athena cybersecurity roles)\n"
    "[athena]\nSigLevel = Required DatabaseOptional TrustedOnly\n"
    "Include = /etc/pacman.d/athena-mirrorlist\n"
)


def sections(path=PACMAN_CONF):
    try:
        raw = Path(path).read_text(encoding="utf-8")
    except OSError:
        return set()
    return {
        m.group(1).lower() for line in raw.splitlines()
        if (m := re.fullmatch(r"\s*\[([a-zA-Z][a-zA-Z0-9_-]*)\]\s*", line))
    }


def fetch_verified(url, limit=131072):
    """HTTPS only and bounded. Used only after explicit APPLY."""
    if urlparse(url).scheme != "https":
        raise ValueError("Only https:// upstream resources are permitted")
    with urlopen(url, timeout=25) as response:
        if urlparse(response.geturl()).scheme != "https":
            raise RuntimeError("Upstream redirected to insecure HTTP")
        result = response.read(limit + 1)
    if not result or len(result) > limit:
        raise RuntimeError("Upstream download empty or unexpectedly large")
    return result


def validate_athena_mirrors(content):
    """Reject injected pacman config sections, commands and insecure mirrors."""
    data = content.decode("utf-8")
    valid_servers = 0
    lines = []
    for line in data.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if not line.startswith("Server = "):
            raise ValueError("Unexpected Athena mirrorlist content")
        url = line.removeprefix("Server = ").strip()
        parsed = urlparse(url.replace("$repo", "athena").replace("$arch", "x86_64"))
        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("Athena mirrorlist must contain only HTTPS servers")
        if not re.fullmatch(r"https://[^\s]+", url):
            raise ValueError("Athena mirror contains unsafe characters")
        valid_servers += 1
        lines.append("Server = " + url)
    if not valid_servers:
        raise ValueError("No active Athena HTTPS mirrors in mirrorlist")
    return ("\n".join(lines) + "\n").encode("utf-8")


def verify_blackarch(content):
    digest = hashlib.sha1(content).hexdigest()
    if digest != BLACKARCH_STRAP_SHA1:
        raise RuntimeError(
            "BlackArch strap.sh changed from its reviewed upstream checksum; "
            "aborting before any repository changes. Review a new script/checksum."
        )
    if not content.startswith(b"#!"):
        raise RuntimeError("BlackArch bootstrap is not an executable script")
    return hashlib.sha256(content).hexdigest()


def verify_athena_fingerprint(key_output):
    compact = re.sub(r"\s+", "", key_output).upper()
    if ATHENA_FINGERPRINT not in compact:
        raise RuntimeError(
            "The imported Athena signing key does not match the independently "
            "published full fingerprint. Aborting before trusting the key."
        )


def _run(argv, *, input=None, capture=False):
    opts = {"check": True}
    if input is not None:
        opts["input"] = input
    if capture:
        opts["capture_output"] = True
        opts["text"] = True
    if input is not None and not capture:
        opts["text"] = True
        opts["stdout"] = subprocess.DEVNULL
    return subprocess.run(argv, **opts)


def prepare_bootstrap(repositories, *, fetch=fetch_verified):
    """Preflight ALL downloads before any root changes."""
    prepared = {}
    if "athena" in repositories:
        prepared["athena"] = validate_athena_mirrors(fetch(ATHENA_MIRRORLIST))
    if "blackarch" in repositories:
        script = fetch(BLACKARCH_SCRIPT)
        prepared["blackarch_sha256"] = verify_blackarch(script)
        prepared["blackarch"] = script
    return prepared


def _backup_conf(run, conf=PACMAN_CONF):
    """Never mutate pacman.conf without first preserving the original."""
    import datetime
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    target = f"{conf}.cmd-toolset-{stamp}.bak"
    run(["sudo", "cp", "-a", "--", str(conf), target])
    return target


def install_repositories(*, existing=None, prepared=None, run=_run, conf=PACMAN_CONF):
    """Call only after user confirmed APPLY and download verification passed."""
    already = set(existing if existing is not None else sections(conf))
    needed = {"athena", "blackarch"} - already
    if not needed:
        return {"added": [], "backup": None}
    if prepared is None or not needed <= set(prepared):
        raise RuntimeError("Repositories were not downloaded and verified")
    # BlackArch's pinned official bootstrap may change pacman.conf/keyring.
    backup = _backup_conf(run, conf=conf)
    with tempfile.TemporaryDirectory(prefix="cmd-toolset-athena-") as td:
        if "athena" in needed:
            # Fetch/import then verify *full* fingerprint before local signing.
            run(["sudo", "pacman-key", "--recv-keys", ATHENA_KEY,
                 "--keyserver", "keys.openpgp.org"])
            key = run(["sudo", "pacman-key", "--finger", ATHENA_KEY],
                      capture=True)
            verify_athena_fingerprint(key.stdout)
            run(["sudo", "pacman-key", "--lsign-key", ATHENA_KEY])
            path = Path(td) / "athena-mirrorlist"
            path.write_bytes(prepared["athena"])
            run(["sudo", "install", "-m", "0644", "--", str(path), MIRROR_DEST])
            run(["sudo", "tee", "-a", str(conf)], input=ATHENA_SECTION)
        if "blackarch" in needed:
            path = Path(td) / "blackarch-strap.sh"
            path.write_bytes(prepared["blackarch"])
            os.chmod(path, 0o600)
            # Exact reviewed bytes; no curl | bash, no arguments from user.
            run(["sudo", "/bin/bash", str(path)])
    return {"added": sorted(needed), "backup": backup,
            "blackarch_script_sha256": prepared.get("blackarch_sha256")}


def role_commands(roles):
    return [["sudo", "cyber-toolkit", role] for role in roles]


def apply_athena_roles(roles, *, existing=None, which=shutil.which,
                       fetch=fetch_verified, run=_run, conf=PACMAN_CONF):
    """One guarded execution sequence for CLI, colon commands, and TUI F5.

    Full system upgrade is required before Athena package installation to
    avoid Arch's unsupported partial upgrades.
    """
    if not roles:
        raise ValueError("Choose at least one Athena role")
    needed = {"athena", "blackarch"} - set(
        existing if existing is not None else sections(conf)
    )
    for tool in ("sudo", "pacman", "pacman-key", "bash"):
        if which(tool) is None:
            raise RuntimeError(f"Required system tool NOT INSTALLED: {tool}")
    prepared = prepare_bootstrap(needed, fetch=fetch)
    repository_result = install_repositories(
        existing=(existing if existing is not None else sections(conf)),
        prepared=prepared, run=run, conf=conf,
    )
    # Never trigger a full upgrade again merely to re-apply roles if both
    # repositories and cyber-toolkit are already present.
    upgraded = bool(needed) or which("cyber-toolkit") is None
    if upgraded:
        run(["sudo", "pacman", "-Syu", "--needed", "cyber-toolkit"])
    for command in role_commands(roles):
        run(command)
    return {"installed_roles": list(roles), "repositories": repository_result,
            "cyber_toolkit": True, "full_system_upgrade": upgraded,
            "executed": True}
