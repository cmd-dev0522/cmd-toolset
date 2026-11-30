"""Pure profile-dependent Textual layout policy; no installer operations."""
from __future__ import annotations

def profile_layout(profile: str, display: str) -> dict:
    if profile not in ("desktop", "server", "custom"):
        raise ValueError("Unknown installation profile")
    if display not in ("headless", "wayland", "x11"):
        raise ValueError("Unknown server display mode")
    desktop = profile in ("desktop", "custom")
    server = profile in ("server", "custom")
    allowed = {
        "headless": (),
        "wayland": ("sway", "labwc"),
        "x11": ("lxqt", "i3"),
    }[display]
    return {
        "profile": profile,
        "display": display,
        "desktop_visible": desktop,
        "server_display_visible": server,
        "server_sessions_visible": server,
        "server_session_options": allowed if server else (),
        "server_help": {
            "headless": "Headless server — no graphical session will be selected.",
            "wayland": "Wayland server — select Sway and/or labwc.",
            "x11": "X11 server — select LXQt and/or i3.",
        }[display] if server else "",
    }
