"""Trusted OS-specific extensions for the single cmd-toolset command.

The universal core owns CLI, OS detection, pacman/Nix policy and engine routing.
Optional sibling repositories add commands and diagnostics only for their OS.
No extension is selected by an alias or by user-controlled PYTHONPATH.
"""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

EXTENSIONS = {
    "cachyos": ("cmd-toolchain-cachy", "extension.py"),
    "athena": ("cmd-toolchain-athena", "extension.py"),
}

def load(profile, workspace=None):
    match = EXTENSIONS.get(profile.variant)
    if match is None:
        return None
    base = Path(workspace) if workspace is not None else Path(__file__).resolve().parents[2]
    path = base / match[0] / match[1]
    if not path.is_file() or path.is_symlink():
        return None
    spec = spec_from_file_location("cmd_toolset_extension_" + profile.variant, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load OS extension " + profile.variant)
    extension = module_from_spec(spec)
    spec.loader.exec_module(extension)
    if getattr(extension, "EXTENSION_ID", None) != profile.variant:
        raise ValueError("OS extension identity mismatch")
    for hook in ("register", "run", "doctor"):
        if not callable(getattr(extension, hook, None)):
            raise ValueError("Missing OS extension hook: " + hook)
    return extension

def describe(profile, extension):
    return {
        "os": profile.variant,
        "active": extension.EXTENSION_ID if extension is not None else None,
        "architecture": "cmd-toolset TUI + cmd-toolset-cli headless; OS extensions automatically loaded",
        "extension_found": extension is not None,
        "independent_extension_commands_required": False,
    }
