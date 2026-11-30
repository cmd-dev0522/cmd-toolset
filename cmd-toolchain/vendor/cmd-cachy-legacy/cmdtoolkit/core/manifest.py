from __future__ import annotations

import ast
from pathlib import Path


class ManifestManager:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.path = self.root / "__manifest__.py"
        self.toolkit_root = self.root / "cmdtoolkit"

    def load(self):
        return ast.literal_eval(self.path.read_text())

    def toolkit_files(self):
        files = []
        for path in sorted(self.toolkit_root.rglob("*")):
            if not path.is_file():
                continue
            if "__pycache__" in path.parts or path.suffix == ".pyc":
                continue
            files.append(path.relative_to(self.root).as_posix())
        return files

    def packages(self):
        packages = {}
        for init_file in sorted(self.toolkit_root.rglob("__init__.py")):
            directory = init_file.parent
            relative = directory.relative_to(self.root)
            package = ".".join(relative.parts)
            files = []
            for path in sorted(directory.glob("*.py")):
                if path.is_file():
                    files.append(path.relative_to(self.root).as_posix())
            packages[package] = files
        return packages

    def stage_catalog(self):
        result = {}
        stage_root = self.toolkit_root / "stages"
        for path in sorted(stage_root.glob("*.py")):
            if path.name == "__init__.py":
                continue
            tree = ast.parse(path.read_text())
            metadata = {}
            for node in tree.body:
                if not isinstance(node, ast.ClassDef):
                    continue
                for item in node.body:
                    if not isinstance(item, ast.Assign) or len(item.targets) != 1:
                        continue
                    target = item.targets[0]
                    if not isinstance(target, ast.Name) or target.id not in {"name", "label", "order"}:
                        continue
                    try:
                        metadata[target.id] = ast.literal_eval(item.value)
                    except (ValueError, TypeError):
                        continue
                if metadata.get("name"):
                    break
            name = str(metadata.get("name", path.stem))
            label = str(metadata.get("label", name.replace("_", " ").title()))
            order = int(metadata.get("order", 500))
            result[name] = {
                "summary": label,
                "usage": f"<prefix>-cachy-cli --install {name}",
                "order": order,
                "module": f"cmdtoolkit.stages.{path.stem}",
            }
        return dict(sorted(result.items(), key=lambda item: (item[1]["order"], item[0])))

    def extension_modules(self):
        result = {}
        for name in ("stages", "plugins", "integrations", "shells"):
            directory = self.toolkit_root / name
            modules = []
            if directory.exists():
                for path in sorted(directory.glob("*.py")):
                    if path.name == "__init__.py":
                        continue
                    modules.append(path.stem)
            result[name] = modules
        return result

    def generated(self, help_catalog, global_help=None):
        data = self.load()
        data["help"] = {
            "usage": "<prefix>-cachy-cli --help [command-or-stage]",
            "global_options": dict(global_help or {}),
            "commands": help_catalog,
            "stages": self.stage_catalog(),
        }
        data["toolkit_files"] = self.toolkit_files()
        data["packages"] = self.packages()
        extensions = dict(data.get("extensions", {}))
        extensions["modules"] = self.extension_modules()
        data["extensions"] = extensions
        data["manifest"] = {
            "auto_update": True,
            "scope": "cmdtoolkit",
        }
        return data

    def synchronize(self, help_catalog, global_help=None):
        data = self.generated(help_catalog, global_help)
        rendered = f"{self.render_value(data)}\n"
        if self.path.read_text() == rendered:
            return False
        try:
            self.path.write_text(rendered)
        except OSError:
            return False
        return True

    def render_value(self, value, level=0):
        indent = "    " * level
        child_indent = "    " * (level + 1)
        if isinstance(value, dict):
            if not value:
                return "{}"
            lines = ["{"]
            for key, item in value.items():
                rendered = self.render_value(item, level + 1)
                lines.append(f"{child_indent}{self.render_string(str(key))}: {rendered},")
            lines.append(f"{indent}}}")
            return "\n".join(lines)
        if isinstance(value, list):
            if not value:
                return "[]"
            lines = ["["]
            for item in value:
                rendered = self.render_value(item, level + 1)
                lines.append(f"{child_indent}{rendered},")
            lines.append(f"{indent}]")
            return "\n".join(lines)
        if isinstance(value, str):
            return self.render_string(value)
        if isinstance(value, bool):
            return "True" if value else "False"
        if value is None:
            return "None"
        return str(value)

    def render_string(self, value: str):
        if "\n" in value:
            body = value.strip("\n").replace("\\", "\\\\").replace("\"\"\"", "\\\"\\\"\\\"")
            return f"\"\"\"\n{body}\n\"\"\""
        escaped = value.replace("\\", "\\\\").replace("\"", "\\\"")
        return f"\"{escaped}\""
