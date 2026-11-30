"""Read-only repository allowlist. No implicit key or pacman.conf changes."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Repo:
    name: str
    supported_on: tuple[str, ...]
    default: bool
    status: str
    note: str

ARCH = ("arch", "cachyos", "endeavouros", "athena")
ALL = {
    "arch": Repo("arch", ARCH, True, "system", "Use distro-provided official repositories"),
    "athena": Repo("athena", ARCH, False, "opt-in", "Check Athena signing keys and mirrors"),
    "blackarch": Repo("blackarch", ARCH, False, "opt-in", "Check BlackArch keyring and mirror"),
    "chaotic-aur": Repo("chaotic-aur", ARCH, False, "opt-in", "Check Chaotic AUR keyring and mirror"),
    "garuda": Repo("garuda", ("cachyos",), False, "opt-in", "Cachy-only curated package allowlist; no system replacement"),
    "archstrike": Repo("archstrike", ("athena",), False, "retired", "Shutdown announced September 2026; never enable"),
    "nixpkgs": Repo("nixpkgs", ARCH, True, "available", "Use installed Nix; no automatic external install scripts"),
}

def _supported(profile, entry):
    if profile.variant not in entry.supported_on:
        return False
    if entry.name == "garuda":
        from .extensions import load
        return load(profile) is not None
    return True

def inventory(profile):
    return [{"name": e.name, "enabled_by_default": e.default,
             "status": e.status, "supported": _supported(profile, e), "note": e.note}
            for e in ALL.values()]

def validate(profile, requested):
    if requested not in ALL:
        raise ValueError("Unknown repository: " + requested)
    entry = ALL[requested]
    if not _supported(profile, entry):
        raise ValueError(requested + " unsupported on " + profile.variant)
    if entry.status == "retired":
        raise ValueError("Retired repository blocked: " + requested)
    return entry
