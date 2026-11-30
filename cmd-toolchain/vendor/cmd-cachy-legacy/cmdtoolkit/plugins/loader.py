from __future__ import annotations

import importlib
import importlib.util
import os
import pkgutil
from pathlib import Path

from .catalog import module_directories


class StageLoader:
    def __init__(self, application):
        self.application = application

    def builtin_modules(self):
        package = importlib.import_module("cmdtoolkit.stages")
        modules = []
        for module_info in pkgutil.iter_modules(package.__path__):
            if module_info.name.startswith("_"):
                continue
            modules.append(importlib.import_module(f"cmdtoolkit.stages.{module_info.name}"))
        return modules

    def external_paths(self, extra_paths=None):
        paths = []
        configured = self.application.context.config.external_stage_path
        if configured:
            paths.append(configured)
        env_paths = os.environ.get("CMD_CACHY_STAGE_PATHS", "")
        paths.extend(Path(item).expanduser() for item in env_paths.split(os.pathsep) if item)
        paths.extend(Path(item).expanduser() for item in (extra_paths or []))
        paths.extend(module_directories(self.application.context.root, self.application.context.config))
        return paths

    def external_modules(self, extra_paths=None):
        modules = []
        for path in self.external_paths(extra_paths):
            if not path.exists() or not path.is_dir():
                continue
            for file_path in sorted(path.glob("*.py")):
                if file_path.name.startswith("_"):
                    continue
                module_name = f"cmdtoolkit_external_{file_path.stem}_{abs(hash(file_path))}"
                spec = importlib.util.spec_from_file_location(module_name, file_path)
                if spec is None or spec.loader is None:
                    continue
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                modules.append(module)
        return modules

    def modules(self, extra_paths=None):
        return [*self.builtin_modules(), *self.external_modules(extra_paths)]
