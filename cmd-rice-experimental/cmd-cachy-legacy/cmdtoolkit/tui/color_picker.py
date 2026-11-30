"""Terminal-native modal color picker for the CMD CachyOS TUI.

Clickable/focusable ANSI-truecolor chips, HSV selectors and an exact hex field.
No dependencies on the installation CLI.
"""

from __future__ import annotations

import colorsys
from dataclasses import dataclass

from textual.app import ComposeResult
from textual.containers import Grid, Horizontal, Vertical
from textual.message import Message
from textual.screen import ModalScreen
from textual.widgets import Input, Select, Static

from .themes import HEX, contrast


def readable_inverse(hex_color: str) -> str:
    """Use inverse RGB; fall back to high-contrast black/white if needed."""
    if not HEX.fullmatch(hex_color):
        return "#ffffff"
    value = hex_color.lower()
    red, green, blue = (int(value[i:i + 2], 16) for i in (1, 3, 5))
    inverse = f"#{255 - red:02x}{255 - green:02x}{255 - blue:02x}"
    if contrast(value, inverse) >= 4.5:
        return inverse
    return max(("#000000", "#ffffff"), key=lambda color: contrast(color, value))


def rgb_to_hsv(hex_color: str) -> tuple[int, int, int]:
    numbers = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    h, s, v = colorsys.rgb_to_hsv(*numbers)
    return round(h * 360) % 360, round(s * 100), round(v * 100)


def hsv_to_hex(h: int, s: int, v: int) -> str:
    rgb = colorsys.hsv_to_rgb(h / 360.0, s / 100.0, v / 100.0)
    return "#" + "".join(f"{round(c * 255):02x}" for c in rgb)


class ColorPickTrigger(Static, can_focus=True):
    """Small colored [pick] label alongside an editable hex input."""

    def __init__(self, role: str):
        super().__init__("[pick]", id=f"theme-pick-{role}", classes="theme-pick-trigger", markup=False)
        self.role = role

    def open_picker(self):
        self.app.open_theme_picker(self.role)

    def on_click(self, event):
        event.stop()
        self.open_picker()

    def on_key(self, event):
        if event.key in ("enter", "space"):
            event.stop()
            event.prevent_default()
            self.open_picker()


class PickerChip(Static, can_focus=True):
    """Mouse- and keyboard-accessible colored terminal swatch."""

    class Chosen(Message):
        def __init__(self, color: str) -> None:
            super().__init__()
            self.color = color

    def __init__(self, color: str, *, id: str | None = None, label: str = "  ▪▪  "):
        super().__init__(label, id=id, classes="picker-chip", markup=False)
        self.color = color

    def on_mount(self):
        self.styles.background = self.color
        self.styles.color = readable_inverse(self.color)

    def on_click(self, event):
        event.stop()
        self.post_message(self.Chosen(self.color))

    def on_key(self, event):
        if event.key in ("enter", "space"):
            event.stop()
            event.prevent_default()
            self.post_message(self.Chosen(self.color))


class PickerAction(Static, can_focus=True):
    class Activated(Message):
        def __init__(self, name: str):
            super().__init__()
            self.name = name

    def __init__(self, label: str, *, id: str):
        super().__init__(label, id=id, classes="picker-action", markup=False)

    def activate(self):
        self.post_message(self.Activated(self.id or ""))

    def on_click(self, event):
        event.stop()
        self.activate()

    def on_key(self, event):
        if event.key in ("enter", "space"):
            event.stop()
            event.prevent_default()
            self.activate()


def suggested_colors() -> list[str]:
    """48 hue/value variations plus eight grayscale swatches."""
    swatches=[]
    for brightness, saturation in ((20, 90),(35, 90),(50, 90),(70, 85),(85, 70),(100, 95)):
        for hue in range(0, 360, 45):
            swatches.append(hsv_to_hex(hue, saturation, brightness))
    swatches.extend(hsv_to_hex(0, 0, i) for i in (0, 12, 25, 38, 50, 70, 85, 100))
    return swatches


class TerminalColorPicker(ModalScreen[str | None]):
    """Pick a color from swatches or adjust H/S/V and hex values."""

    BINDINGS = [
        ("escape", "cancel", "Cancel"),
        ("ctrl+enter", "accept", "Use color"),
    ]
    CSS = """
    TerminalColorPicker { align: center middle; background: #000000 60%; }
    #picker-dialog {
        width: 70; max-width: 95%; height: auto;
        background: $cmd-sidebar;
        border: ascii $cmd-border;
        padding: 1 2;
    }
    #picker-title { height: 1; text-style: bold; color: $cmd-accent; }
    #picker-description { height: 1; color: $cmd-muted; }
    #picker-grid { layout: grid; grid-size: 8; grid-gutter: 0 1; height: auto; margin: 1 0; }
    .picker-chip { height: 1; width: 100%; content-align: center middle; }
    .picker-chip:focus { text-style: bold underline; }
    #picker-controls { height: 2; }
    .picker-channel { height: 2; width: 1fr; }
    .picker-channel-label { height: 1; color: $cmd-muted; }
    .picker-channel Select { height: 1; min-height: 1; }
    #picker-hex-line { height: 1; margin-top: 1; }
    #picker-hex-label { height: 1; width: 8; color: $cmd-muted; }
    #picker-hex { height: 1; width: 18; border: none; }
    #picker-sample { height: 1; width: 1fr; content-align: center middle; }
    #picker-hint { height: 2; color: $cmd-muted; margin-top: 1; }
    #picker-actions { height: 1; margin-top: 1; }
    .picker-action {
        height: 1; width: auto; min-width: 13; margin-right: 3;
        padding: 0 1; background: $cmd-surface;
        color: $cmd-text; text-style: bold;
    }
    .picker-action:focus { background: $cmd-selection; color: $cmd-selection-text; }
    """

    def __init__(self, role: str, starting_color: str):
        super().__init__()
        self.role = role
        self.current = starting_color.lower() if HEX.fullmatch(starting_color) else "#121820"
        self._editing = False
        self._pending_select_updates: dict[str, int] = {}

    def compose(self) -> ComposeResult:
        h,s,v = rgb_to_hsv(self.current)
        with Vertical(id="picker-dialog"):
            yield Static(f"/color-picker  {self.role}", id="picker-title")
            yield Static("Select a swatch or adjust HSV; hex entry remains editable.", id="picker-description")
            with Grid(id="picker-grid"):
                for index, color in enumerate(suggested_colors()):
                    yield PickerChip(color, id=f"picker-chip-{index}")
            with Horizontal(id="picker-controls"):
                with Vertical(classes="picker-channel"):
                    yield Static("HUE", classes="picker-channel-label")
                    yield Select([(f"{i}°", i) for i in range(360)], value=h,
                                 allow_blank=False, id="picker-hue", compact=True)
                with Vertical(classes="picker-channel"):
                    yield Static("SATURATION", classes="picker-channel-label")
                    yield Select([(f"{i}%", i) for i in range(101)], value=s,
                                 allow_blank=False, id="picker-saturation", compact=True)
                with Vertical(classes="picker-channel"):
                    yield Static("BRIGHTNESS", classes="picker-channel-label")
                    yield Select([(f"{i}%", i) for i in range(101)], value=v,
                                 allow_blank=False, id="picker-brightness", compact=True)
            with Horizontal(id="picker-hex-line"):
                yield Static("HEX", id="picker-hex-label")
                yield Input(value=self.current, id="picker-hex", compact=True)
                yield Static(f" SAMPLE {self.current}", id="picker-sample", markup=False)
            yield Static("Mouse click = choose chip | Tab/Enter = keyboard | Esc = cancel", id="picker-hint")
            with Horizontal(id="picker-actions"):
                yield PickerAction("[use color]", id="picker-accept")
                yield PickerAction("[cancel]", id="picker-cancel")

    def on_mount(self):
        self.update_sample()
        self.set_focus(self.query_one("#picker-hex", Input))

    def update_sample(self):
        sample = self.query_one("#picker-sample", Static)
        field = self.query_one("#picker-hex", Input)
        sample.update(f" SAMPLE {self.current.upper()} ")
        for widget in (sample, field):
            widget.styles.background = self.current
            widget.styles.color = readable_inverse(self.current)

    def on_picker_chip_chosen(self, event: PickerChip.Chosen):
        self.current = event.color
        self.dismiss(self.current)

    def on_picker_action_activated(self, event: PickerAction.Activated):
        if event.name == "picker-accept":
            self.action_accept()
        elif event.name == "picker-cancel":
            self.action_cancel()

    def on_select_changed(self, event: Select.Changed):
        if self._editing or not self.is_mounted:
            return
        controls = ("#picker-hue","#picker-saturation","#picker-brightness")
        if event.select.id not in {"picker-hue","picker-saturation","picker-brightness"}:
            return
        expected = self._pending_select_updates.pop(event.select.id, None)
        if expected is not None and event.value == expected:
            return
        self._editing=True
        try:
            values = [int(self.query_one(name,Select).value) for name in controls]
            self.current=hsv_to_hex(*values)
            self.query_one("#picker-hex",Input).value=self.current
            self.update_sample()
        finally:
            self._editing=False

    def on_input_changed(self, event: Input.Changed):
        if event.input.id!="picker-hex" or self._editing:
            return
        if HEX.fullmatch(event.value):
            self.current=event.value.lower()
            h,s,v=rgb_to_hsv(self.current)
            self._editing=True
            try:
                for widget,value in zip(("#picker-hue","#picker-saturation","#picker-brightness"),(h,s,v)):
                    selector = self.query_one(widget,Select)
                    if selector.value != value:
                        self._pending_select_updates[widget.removeprefix("#")] = value
                        selector.value = value
            finally:
                self._editing=False
            self.update_sample()

    def action_accept(self):
        value=self.query_one("#picker-hex",Input).value.strip()
        if HEX.fullmatch(value):
            self.dismiss(value.lower())
        else:
            self.notify("Enter a full six-digit hex color (#RRGGBB)",severity="error")

    def action_cancel(self):
        self.dismiss(None)
