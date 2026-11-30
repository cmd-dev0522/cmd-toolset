from __future__ import annotations

from abc import ABC, abstractmethod


class Stage(ABC):
    name = ""
    label = ""
    order = 100
    requires_root = True

    def __init__(self, application):
        self.application = application
        self.context = application.context

    @abstractmethod
    def run(self):
        raise NotImplementedError


__all__ = ["Stage"]
