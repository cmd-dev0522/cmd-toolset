from __future__ import annotations

import inspect

from cmdtoolkit.stages import Stage
from cmdtoolkit.core.rice_policy import is_rice_stage

from .loader import StageLoader


class StageRegistry:
    def __init__(self, application):
        self.application = application
        self.loader = StageLoader(application)
        self._classes = {}

    def register(self, stage_class):
        if not inspect.isclass(stage_class) or not issubclass(stage_class, Stage) or stage_class is Stage:
            raise TypeError(f"External stage must inherit Stage: {stage_class}")
        if not stage_class.name:
            raise ValueError(f"Stage class has no name: {stage_class.__name__}")
        self._classes[stage_class.name] = stage_class
        return stage_class

    def discover(self, extra_paths=None):
        for module in self.loader.modules(extra_paths):
            self.register_module(module)
        return self

    def register_module(self, module):
        register = getattr(module, "register", None)
        if callable(register):
            register(self)
            return
        for _, candidate in inspect.getmembers(module, inspect.isclass):
            if candidate.__module__ == module.__name__ and issubclass(candidate, Stage) and candidate is not Stage:
                self.register(candidate)

    def stages(self):
        instances = [stage_class(self.application) for stage_class in self._classes.values()]
        return sorted(
            instances,
            key=lambda stage: (1 if is_rice_stage(stage) else 0, stage.order, stage.name),
        )

    def names(self):
        return [stage.name for stage in self.stages()]

    def get(self, name: str):
        stage_class = self._classes.get(name)
        if stage_class is None:
            raise KeyError(f"Unknown stage: {name}")
        return stage_class(self.application)
