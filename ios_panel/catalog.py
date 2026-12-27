# SPDX-License-Identifier: GPL-3.0-or-later
"""Read the exact Typer runtime used by pymobiledevice3, without calling commands."""

import enum
import importlib.metadata
import json
from pathlib import Path
import re
from typing import get_args

from .config import VERSION

TYPE_ATTRIBUTES = (
    "min", "max", "min_open", "max_open", "clamp", "exists", "file_okay", "dir_okay",
    "readable", "writable", "allow_dash", "mode", "formats",
)


def official_paths():
    reference = Path(__file__).with_name("official_commands.json")
    return set(json.loads(reference.read_text(encoding="utf-8"))["paths"])


def preview():
    nodes = {(): {"path": [], "group": True, "params": [], "help": "", "invoke": False}}
    for name in sorted(official_paths()):
        path = tuple(name.split())
        for size in range(1, len(path) + 1):
            key = path[:size]
            group = size < len(path)
            nodes.setdefault(key, {"path": list(key), "group": group, "params": [], "help": "", "invoke": False})
    return list(nodes.values())


def literal(value):
    if isinstance(value, enum.Enum):
        return literal(value.value)
    if isinstance(value, (list, tuple)):
        return [literal(item) for item in value]
    if isinstance(value, Path):
        return str(value)
    return value if isinstance(value, (str, int, float, bool, type(None))) else None


def describe_type(kind):
    class_name = type(kind).__name__
    result = {"kind": class_name, "type": getattr(kind, "name", class_name)}
    if class_name == "Tuple":
        result["items"] = [describe_type(item) for item in kind.types]
    if hasattr(kind, "choices"):
        result["choices"] = [str(literal(choice)) for choice in kind.choices]
        result["case_sensitive"] = getattr(kind, "case_sensitive", True)
    for key in TYPE_ATTRIBUTES:
        if hasattr(kind, key):
            result[key] = literal(getattr(kind, key))
    return result


def describe_typer_type(descriptor):
    """Translate Typer's annotation-based parameters into the form's type schema."""
    annotation = descriptor.annotation
    info = descriptor.parameter_info
    if descriptor.is_tuple or descriptor.is_list:
        from typer._coercion import resolve_type_descriptor

        items = [describe_typer_type(resolve_type_descriptor(item, info)) for item in get_args(annotation)]
        if descriptor.is_list:
            return items[0]
        return {"kind": "Tuple", "type": "tuple", "items": items}
    if descriptor.is_choice:
        return {"kind": "Choice", "type": "choice", "choices": [str(literal(choice)) for choice in descriptor.choices],
                "case_sensitive": descriptor.case_sensitive}

    kind, name = "StringParamType", getattr(annotation, "__name__", "text")
    if descriptor.is_file:
        kind, name = "File", "filename"
    elif descriptor.is_path:
        kind, name = "Path", "path"
    elif info.parser is None:
        if annotation is int:
            kind, name = ("IntRange" if descriptor.is_ranged else "IntParamType"), "integer"
        elif annotation is float:
            kind, name = ("FloatRange" if descriptor.is_ranged else "FloatParamType"), "float"
        elif annotation is bool:
            kind, name = "BoolParamType", "boolean"
        elif descriptor.is_datetime:
            kind, name = "DateTime", "datetime"
    result = {"kind": kind, "type": name}
    attributes = ()
    if kind == "Path":
        attributes = ("exists", "file_okay", "dir_okay", "readable", "writable", "allow_dash")
    elif kind in ("IntRange", "FloatRange"):
        attributes = ("min", "max", "min_open", "max_open", "clamp")
    elif kind == "DateTime":
        attributes = ("formats",)
    for key in attributes:
        if (value := getattr(info, key, None)) is not None:
            result[key] = literal(value)
    if descriptor.is_file:
        from typer._param_types import resolve_file_mode

        result["mode"] = resolve_file_mode(info, descriptor.file_annotation)
    return result


def describe_param(param):
    option = param.param_type_name == "option"
    keys = list(param.opts) if option else []
    keys.sort(key=lambda key: not key.startswith("--"))
    opposite = list(param.secondary_opts) if option else []
    name = param.name or "value"
    help_text = getattr(param, "help", None) or ""
    sensitive = bool(
        getattr(param, "hide_input", False)
        or re.search(r"(?:^|_)(?:pass(?:code|phrase|word)?|pin|secret|token|credential|api_key|private_key|cookie)(?:_|$)", name)
    )
    if hasattr(param, "type_descriptor"):
        field_type = describe_typer_type(param.type_descriptor)
    else:
        field_type = describe_type(param.type)
    return {
        "name": name,
        "label": getattr(param, "human_readable_name", None) or name,
        "option": option,
        "opts": keys,
        "opposite": opposite,
        "flag": bool(getattr(param, "is_flag", False)),
        "flag_value": literal(getattr(param, "flag_value", None)),
        "count": bool(getattr(param, "count", False)),
        "multiple": bool(getattr(param, "multiple", False)),
        "nargs": param.nargs,
        "required": param.required,
        "default": None if sensitive else literal(param.default),
        "dynamic_default": callable(param.default),
        "type": field_type,
        "help": help_text,
        "envvar": literal(getattr(param, "envvar", None)),
        "sensitive": sensitive,
        "prompt": bool(getattr(param, "prompt", False)),
        "metavar": getattr(param, "metavar", None),
    }


def generate():
    import typer
    from pymobiledevice3 import __main__ as cli

    version = importlib.metadata.version("pymobiledevice3")
    if version != VERSION:
        raise RuntimeError(f"必要な版は {VERSION} です。インストールされている版は {version} です。")
    root = typer.main.get_command(cli.app)
    nodes = []
    errors = []

    def visit(command, path, parent=None):
        settings = dict(command.context_settings or {})
        settings["resilient_parsing"] = True
        context = command.context_class(command, info_name=path[-1] if path else "pymobiledevice3",
                                        parent=parent, **settings)
        group = hasattr(command, "list_commands")
        visible = [
            describe_param(param) for param in command.get_params(context) if not getattr(param, "hidden", False)
        ]
        nodes.append({
            "path": path, "group": group, "help": command.help or "",
            "invoke": not group or bool(command.invoke_without_command),
            "params": visible,
        })
        if group:
            for name in command.list_commands(context):
                child_path = [*path, name]
                try:
                    child = command.get_command(context, name)
                    if child is not None and not child.hidden:
                        visit(child, child_path, context)
                except Exception as error:
                    errors.append({"path": child_path, "error": f"{type(error).__name__}: {error}"})

    visit(root, [])
    leaves = {" ".join(row["path"]) for row in nodes if not row["group"]}
    documented = official_paths()
    try:
        official = set(cli.Pmd3TyperGroup.load_all_commands())
        missing = sorted(official - leaves)
        extra = sorted(leaves - official)
    except Exception as error:
        official, missing, extra = None, [], []
        errors.append({"path": [], "error": f"公式一覧の取得に失敗しました: {error}"})
    return {
        "version": version, "nodes": nodes, "errors": errors,
        "audit": {
            "upstream_leaves": len(official) if official is not None else None,
            "gui_leaves": len(leaves),
            "gui_groups": sum(node["group"] and bool(node["path"]) for node in nodes),
            "parameters": sum(len(node["params"]) for node in nodes),
            "missing": missing, "extra": extra,
            "documented_leaves": len(documented),
            "documented_missing": sorted(documented - leaves),
            "documented_extra": sorted(leaves - documented),
        },
    }


if __name__ == "__main__":
    print(json.dumps(generate(), ensure_ascii=False, default=str))
