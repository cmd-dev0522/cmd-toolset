from __future__ import annotations

from .base import ShellAdapter
from .bash import BashShellAdapter
from .fish import FishShellAdapter
from .zsh import ZshShellAdapter


class ShellIntegration:
    adapter_classes = {
        "bash": BashShellAdapter,
        "zsh": ZshShellAdapter,
        "fish": FishShellAdapter,
    }

    def __init__(self, context):
        self.context = context
        self.adapter_classes = dict(self.adapter_classes)

    def names(self):
        return sorted(self.adapter_classes)

    def register(self, adapter_class):
        self.adapter_classes[adapter_class.name] = adapter_class

    def render(self, shell_name: str):
        adapter_class = self.adapter_classes.get(shell_name)
        if adapter_class is None:
            available = ", ".join(self.names())
            raise ValueError(f"Unsupported shell {shell_name}. Available adapters: {available}")
        return adapter_class(self.context).render()


__all__ = [
    "BashShellAdapter",
    "FishShellAdapter",
    "ShellAdapter",
    "ShellIntegration",
    "ZshShellAdapter",
]
