# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate form values and create argument vectors without shell quoting."""

import math
from pathlib import Path


class InputError(ValueError):
    pass


def parts(param):
    field_type = param["type"]
    if field_type.get("items"):
        return field_type["items"]
    return [field_type] * max(1, param["nargs"])


def validate(value, field_type, label):
    if "\0" in value:
        raise InputError(f"{label} に NUL 文字は使用できません。")
    kind = field_type["kind"]
    if kind in ("IntParamType", "IntRange", "FloatParamType", "FloatRange"):
        try:
            number = int(value) if kind.startswith("Int") else float(value)
        except ValueError:
            raise InputError(f"{label} に数値を入力してください。") from None
        if isinstance(number, float) and not math.isfinite(number):
            raise InputError(f"{label} には有限の数値を入力してください。")
        if not field_type.get("clamp"):
            low, high = field_type.get("min"), field_type.get("max")
            if ((low is not None and (number < low or (number == low and field_type.get("min_open"))))
                    or (high is not None and (number > high or (number == high and field_type.get("max_open"))))):
                raise InputError(f"{label} が範囲外です（{low if low is not None else '制限なし'} ～ "
                                 f"{high if high is not None else '制限なし'}）。")
    if choices := field_type.get("choices"):
        candidates = choices if field_type.get("case_sensitive", True) else [choice.casefold() for choice in choices]
        key = value if field_type.get("case_sensitive", True) else value.casefold()
        if key not in candidates:
            raise InputError(f"{label} を選択してください。")
    if kind in ("Path", "File", "FilePath", "DirectoryPath") and not (value == "-" and (
            field_type.get("allow_dash") or kind == "File")):
        path = Path(value or ".").expanduser()
        try:
            exists = path.exists()
            if (field_type.get("exists") or (kind == "File" and field_type.get("mode", "").startswith("r"))) and not exists:
                raise InputError(f"{label} のファイルまたはフォルダが見つかりません。")
            if exists and not field_type.get("dir_okay", True) and path.is_dir():
                raise InputError(f"{label} にファイルを指定してください。")
            if exists and not field_type.get("file_okay", True) and not path.is_dir():
                raise InputError(f"{label} にフォルダを指定してください。")
        except OSError as error:
            raise InputError(f"{label} のパスを確認してください。") from error
        return str(path) if value.startswith("~") else value
    return value


def build_args(nodes, values, help_only=False):
    """values maps (command path, parameter name) to flags, counts, or rows of strings."""
    argv, secrets = [], []
    for index, node in enumerate(nodes):
        path = tuple(node["path"])
        if path:
            argv.append(path[-1])
        if help_only and index == len(nodes) - 1:
            argv.append("--help")
            break
        options, positional, omitted = [], [], []
        for param in node["params"]:
            value = values.get((path, param["name"]))
            if value is None:
                if param["required"] and not param["prompt"]:
                    raise InputError(f"{param['label']} は必須です。")
                if not param["option"]:
                    omitted.append(param)
                continue
            key = param["opts"][0] if param["option"] else None
            if param["count"]:
                try:
                    count = int(value)
                except ValueError:
                    raise InputError(f"{param['label']} の回数を整数で入力してください。") from None
                if not 0 <= count <= 1000:
                    raise InputError(f"{param['label']} の回数は 0 ～ 1000 の範囲で入力してください。")
                options.extend([key] * count)
                continue
            if param["flag"]:
                options.append(value)
                continue
            types = parts(param)
            for row in value:
                if len(row) != len(types):
                    raise InputError(f"{param['label']} には {len(types)} 個の値が必要です。")
                validated = [validate(item, kind, param["label"]) for item, kind in zip(row, types)]
                if param["sensitive"]:
                    secrets.extend(item for item in validated if item)
                if key:
                    options.extend([key, *validated])
                else:
                    for previous in omitted:
                        default = previous["default"]
                        if previous["nargs"] != 1 or default is None:
                            raise InputError(f"{param['label']} を指定する前に {previous['label']} を入力してください。")
                        positional.append(str(default))
                    omitted.clear()
                    positional.extend(validated)
        argv.extend(options)
        if positional:
            if any(value.startswith("-") for value in positional):
                argv.append("--")
            argv.extend(positional)
    return argv, secrets


def check_coordinates(latitude, longitude):
    for value, maximum, name in ((latitude, 90, "緯度"), (longitude, 180, "経度")):
        try:
            degrees = float(value)
        except ValueError:
            raise InputError(f"{name}を数値で入力してください。") from None
        if not math.isfinite(degrees) or abs(degrees) > maximum:
            raise InputError(f"{name}は −{maximum} ～ {maximum} の範囲です。")
