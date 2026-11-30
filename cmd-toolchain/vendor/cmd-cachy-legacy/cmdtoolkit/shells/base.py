from __future__ import annotations


class ShellAdapter:
    name = ""

    def __init__(self, context):
        self.context = context

    def render(self):
        raise NotImplementedError
