"""TUI-only toolkit heading derived from prefix and optional direct alias."""

from __future__ import annotations


def toolkit_banner(prefix: str | None, command_phrase: str | None) -> str:
    """Format the visible banner without changing registered shell commands.

    The default prefix (or an empty prefix) is CMD. A direct alias takes
    precedence over the visible command name but not over toolkit branding.
    """
    active_prefix = str(prefix or "").strip().strip("-") or "cmd"
    direct_alias = str(command_phrase or "").strip().strip("-")
    if direct_alias:
        command_name = direct_alias
    elif active_prefix.lower() == "cmd":
        command_name = "cmd-cachy"
    else:
        command_name = f"{active_prefix}-cmd"
    return f"{command_name}  ::  {active_prefix.upper()} CachyOS Toolkit"
