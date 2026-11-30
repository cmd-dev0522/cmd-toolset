"""Shared Hyprland rice policy for CLI, TUI, and external stage plugins.

A rice is an alternative desktop customization, not an independent
installation group. Multiple enabled rice stages must never be processed
in a single install plan. Removal of an existing rice is *not* implied.
"""
from __future__ import annotations


BUILTIN_RICE_STAGES = frozenset({
    "hyprland_illogical_impulse",
    "hyprland_ryoku",
    "hyprland_caelestia",
    "hyprland_ambxst",
    "hyprland_custom_rice",
})

RICE_CATEGORIES = frozenset({
    "hyprland rice",
    "hyprland rices",
    "hyprland shells",
    "rice",
})


class RiceSelectionConflict(ValueError):
    """The configured toolkit stages enable more than one Hyprland rice."""

    def __init__(self, names):
        self.names = tuple(sorted(names))
        pretty = ", ".join(self.names)
        super().__init__(
            "Only one Hyprland rice may be enabled. "
            f"Conflicting stages: {pretty}. "
            "Disable all but one rice in the YAML or TUI before "
            "running plan, verify, or install."
        )


def is_rice_stage(stage) -> bool:
    """Identify built-in and registered external rice stages."""
    name = str(getattr(stage, "name", ""))
    kind = str(getattr(stage, "tui_kind", "")).strip().lower()
    category = str(getattr(stage, "tui_category", "")).strip().lower()
    return (
        name in BUILTIN_RICE_STAGES
        or name.startswith("hyprland_rice_")
        or kind == "hyprland_rice"
        or category in RICE_CATEGORIES
    )


def enabled_rices(config, stages) -> tuple[str, ...]:
    """Check raw YAML stage switches, not profile-filtered installation state."""
    names = {
        stage.name
        for stage in stages
        if is_rice_stage(stage) and config.stages.get(stage.name, False)
    }
    return tuple(sorted(names))


def validate_rice_selection(config, stages) -> tuple[str, ...]:
    """Fail closed on conflicting rice stages; never uninstall automatically."""
    selected = enabled_rices(config, stages)
    if len(selected) > 1:
        raise RiceSelectionConflict(selected)
    return selected



def rice_preview_lines(config, stages, inventory=None) -> tuple[str, ...]:
    """Explain the selected final-phase rice and its non-destructive preflight.

    Called by TUI and CLI; does not install, uninstall, or alter the greeter.
    """
    selected = validate_rice_selection(config, stages)
    if not selected:
        return (
            "FINAL PHASE / disabled: no rice selected.",
            "Base system, packages, services and validation run without ricing.",
        )
    stage_name = selected[0]
    stage = next(stage for stage in stages if stage.name == stage_name)
    display_name = str(getattr(stage, "label", stage_name))
    result = [
        f"FINAL PHASE / {display_name} [{stage_name}]",
        "Runs after post_validate + post_verify, only if earlier stages pass.",
        "Prepare or select a user-owned profile; retain shared libraries and other rices.",
    ]
    if inventory is not None:
        result.append(
            "Hyprland base: "
            + ("already installed" if inventory.get("installed") else "will be installed in base phase")
        )
        collisions = inventory.get("conflicts", [])
        if collisions:
            result.append(
                "Retained Noctalia packages (shared host): " + ", ".join(collisions)
            )
        else:
            result.append("Noctalia packages: none detected.")
        legacy = inventory.get("noctalia_legacy_files", [])
        refs = inventory.get("noctalia_legacy_references", [])
        if legacy or refs:
            result.append(
                f"Noctalia user-theme cleanup: {len(legacy)} files and {len(refs)} references."
            )
        paths = inventory.get("config_paths", [])
        result.append(
            f"Existing desktop config paths detected: {len(paths)} (backup before rice)."
        )
    result.extend([
        "No automatic greeter switch or greeter restart by the CMD rice manager.",
        "Upstream installers may modify desktop files; review them before use.",
        "Switching saved user rice configurations preserves the old profile and packages.",
    ])
    return tuple(result)
