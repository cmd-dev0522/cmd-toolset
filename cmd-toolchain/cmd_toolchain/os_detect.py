"""Detect Debian and Arch variants from /etc/os-release."""
from dataclasses import dataclass
from pathlib import Path
import re

DEBIAN = {"debian", "ubuntu", "kali"}
ARCH = {"arch", "archlinux", "cachyos", "cachy", "endeavouros", "endeavour", "athena", "athenaos"}

@dataclass(frozen=True)
class OSProfile:
    id: str
    family: str
    variant: str
    provider: str
    supports_nix: bool = True

def parse_os_release(source: str) -> dict[str, str]:
    parsed = {}
    for line in source.splitlines():
        text = line.strip()
        if not text or text.startswith("#") or "=" not in text:
            continue
        key, value = text.split("=", 1)
        if not re.fullmatch(r"[A-Z0-9_]+", key):
            continue
        value = value.strip()
        if (value.startswith('"') and value.endswith('"')) or (
            value.startswith("'") and value.endswith("'")
        ):
            value = value[1:-1]
        parsed[key] = value
    return parsed

def detect(values: dict[str, str]) -> OSProfile:
    identity = values.get("ID", "").lower()
    like = values.get("ID_LIKE", "").lower().split()
    candidates = [identity] + like
    if not any(word in DEBIAN | ARCH for word in candidates):
        raise ValueError("Unsupported OS: " + (identity or "unknown"))
    family = "debian" if identity in DEBIAN else ("arch" if any(x in ARCH for x in candidates) else "debian")
    variant = {
        "cachy": "cachyos", "cachyos": "cachyos",
        "endeavour": "endeavouros", "endeavouros": "endeavouros",
        "athenaos": "athena", "athena": "athena",
    }.get(identity, identity)
    if variant not in DEBIAN | ARCH:
        variant = "arch" if family == "arch" else "debian"
    return OSProfile(identity, family, variant, "pacman" if family == "arch" else "nix")

def current(path: Path = Path("/etc/os-release")) -> OSProfile:
    return detect(parse_os_release(path.read_text(encoding="utf-8")))
