"""Compact Kali Purple tool labels, package-source and installation status.

Pure rendering helper. No subprocess or network calls. Distinguishes confirmed
pacman installations, private source receipts, unknown Nix state and
unreviewed/deferred installers; never labels an unverified tool installable.
"""
from __future__ import annotations
from dataclasses import dataclass

GROUP_TITLES = {
    "all": ("All tools", "Defensive security catalog"),
    "identify": ("Identify", "Asset discovery and assessment"),
    "protect": ("Protect", "System protection"),
    "detect": ("Detect", "Threat detection"),
    "respond": ("Respond", "Incident response and investigation"),
    "recover": ("Recover", "Evidence and data recovery"),
    "forensics": ("Forensics", "Digital forensic analysis"),
    "featured": ("Featured", "Security monitoring platforms"),
    "selected": ("Selected tools", "Your chosen security tools"),
}
SOURCE_LABELS = {
    "arch": "Arch",
    "blackarch": "BlackArch",
    "chaotic": "Chaotic-AUR",
    "nix": "Nix",
}

@dataclass(frozen=True)
class KaliLabel:
    label: str
    tooltip: str
    source: str
    status: str
    method: str
    installed: bool
    deferred: bool

def category_heading(group: str) -> str:
    title, description = GROUP_TITLES.get(group, GROUP_TITLES["all"])
    return f"Kali Purple / {title} — {description}"

def method_for_tool(tool: dict, repos=()) -> tuple[str, str, bool]:
    """Return display name, package identity, whether installation is deferred."""
    providers = tool.get("providers", {})
    for source in ("arch", "blackarch", "chaotic", "nix"):
        candidate = providers.get(source)
        if not candidate:
            continue
        label = f"{SOURCE_LABELS[source]}: {candidate}"
        if source == "blackarch" and "blackarch" not in repos:
            return label, source, True
        if source == "chaotic" and "chaotic-aur" not in repos:
            return label, source, True
        return label, source, False
    if tool.get("recipe"):
        return "Pinned Python source", "source", False
    strategy = tool.get("strategy", "review")
    return {
        "service": ("Service review", "service", True),
        "alias": ("Alias review", "alias", True),
        "source": ("Source review", "source-review", True),
        "python": ("Python review", "python-review", True),
        "special": ("Kali-only review", "special", True),
    }.get(strategy, ("No verified installation method", "review", True))

def format_tool(tool: dict, installed=(), *, repos=(), nix_available=False,
                source_receipt=False, max_description=55) -> KaliLabel:
    packages = installed if isinstance(installed, dict) else {name:"" for name in installed}
    pkg_candidates = [tool["id"], tool.get("name", "")]
    provider_details = tool.get("providers", {})
    pkg_candidates.extend(pkg for provider, pkg in provider_details.items()
                          if pkg and provider != "nix")
    known = next((name for name in pkg_candidates if name in packages), None)
    install_name, method, deferred = method_for_tool(tool, repos=repos)

    confirmed = bool(known is not None or source_receipt)
    if confirmed:
        version = str(packages.get(known, "")) if known else ""
        status = "✓ INSTALLED" + (f" {version}" if version else "")
        deferred = False
    elif method == "nix" and nix_available:
        status = "◌ NIX STATUS UNKNOWN"
    else:
        status = "○ NOT INSTALLED"

    if method == "nix" and not nix_available and not confirmed:
        deferred = True
    desc = " ".join(str(tool.get("short_description") or "").split())
    if not desc:
        desc = "Description not yet verified"
    if len(desc) > max_description:
        desc = desc[:max_description - 1].rsplit(" ", 1)[0].rstrip() + "…"
    # Parenthesized source and installation state mirror existing curated-app labels.
    text = f"{tool['name']} — {desc}  ({install_name})  {status}"
    if deferred and not confirmed:
        text += " · DEFERRED"
    alternatives = [
        f"{SOURCE_LABELS[source]}: {package}"
        for source, package in provider_details.items()
        if package and source in SOURCE_LABELS
    ]
    detail = [
        str(tool.get("name")),
        str(tool.get("short_description") or "Description unavailable"),
        "Install method: " + install_name,
        "Installation status: " + status,
    ]
    if alternatives:
        detail.append("Available sources: " + "; ".join(alternatives))
    if deferred:
        detail.append("Installation requires prerequisites or review; see F5 preview")
    if tool.get("review_note"):
        detail.append("Review: " + str(tool["review_note"]))
    if tool.get("source_url"):
        detail.append("Upstream: " + str(tool["source_url"]))
    if tool.get("recipe"):
        detail.append("Pinned commit: " + tool["recipe"]["commit"])
    return KaliLabel(label=text, tooltip="\n".join(detail),
                     source=install_name, status=status, method=method,
                     installed=confirmed, deferred=deferred)
