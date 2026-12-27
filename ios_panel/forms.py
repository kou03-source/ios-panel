# SPDX-License-Identifier: GPL-3.0-or-later
"""Tk widgets generated from the command's declared parameters."""

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk

from .inputs import parts
from .operations import FIELD_GUIDES, MIRROR, SCREENSHOT, WIFI_PAIR, japanese, option_note, title

FG_MUTED = "#526781"


class ScrollFrame(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, background="#ffffff", borderwidth=0, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self, command=self.canvas.yview)
        self.body = ttk.Frame(self.canvas, style="Panel.TFrame")
        window = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda _event: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda event: self.canvas.itemconfigure(window, width=event.width))
        self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.canvas.pack(fill="both", expand=True)
        self.wheel_tag = "IOSPanelForm:" + str(self)
        self.bind_class(self.wheel_tag, "<MouseWheel>", self._mousewheel)

    def _mousewheel(self, event):
        self.canvas.yview_scroll(-int(event.delta / 120), "units")
        return "break"

    def bind_wheel(self, widget=None):
        widget = widget or self.body
        if self.wheel_tag not in widget.bindtags():
            widget.bindtags((self.wheel_tag, *widget.bindtags()))
        for child in widget.winfo_children():
            self.bind_wheel(child)


class Field:
    def __init__(self, parent, path, param, initial=None, *, brief=False):
        self.param = param
        self.path = path
        self.rows = []
        self.repeat = param["multiple"] or param["nargs"] == -1
        name = param["name"]
        command = " ".join(path)
        self.frame = ttk.Frame(parent, style="Panel.TFrame", padding=(0, 6))
        self.frame.pack(fill="x")
        header = ttk.Frame(self.frame, style="Panel.TFrame")
        header.pack(fill="x")
        check_label = {
            (MIRROR, "remotepairing"): "Wi-Fiで接続する（--remotepairing）",
            (WIFI_PAIR, "pair"): "USBでWi-Fi接続用の登録を作成する（--pair）",
        }.get((command, name))
        labels = {
            (MIRROR, "remotepairing"): "Wi-Fiで接続",
            (WIFI_PAIR, "pair"): "Wi-Fi接続を登録",
            ("afc pull", "local_file"): "PC上の保存先", ("afc push", "local_file"): "PC上のコピー元",
            ("afc pull", "remote_file"): "端末内のコピー元", ("afc push", "remote_file"): "端末内の保存先",
            ("apps install", "package"): "IPAファイル", ("apps uninstall", "bundle_id"): "削除するアプリのID",
        }
        label = labels.get((command, name), japanese(name))
        label = label if label != name else param["label"]
        declaration = " / ".join(param["opts"] + param["opposite"]) if param["option"] else param["label"]
        ttk.Label(header, text=label, style="Field.TLabel").pack(side="left")
        ttk.Label(header, text=("必須" if param["required"] else "任意"), style="Meta.TLabel", padding=(8, 0)).pack(side="left")
        details = self._description(declaration)
        if not brief or label == param["label"]:
            ttk.Label(self.frame, text=details, style="Meta.TLabel", wraplength=740).pack(anchor="w", pady=(1, 2))
        if hint := FIELD_GUIDES.get((command, name)):
            ttk.Label(self.frame, text=hint, style="Meta.TLabel", wraplength=740).pack(anchor="w", pady=(0, 4))
        elif param["help"]:
            ttk.Label(self.frame, text=param["help"], style="Meta.TLabel", wraplength=740).pack(anchor="w", pady=(0, 4))
        if brief and param["default"] is not None:
            ttk.Label(self.frame, text=f"既定値　{param['default']}", style="Meta.TLabel").pack(anchor="w")
        if note := option_note(path, param):
            ttk.Label(self.frame, text=note, style="Warning.TLabel", wraplength=535).pack(anchor="w", pady=(0, 4))
        if param["count"]:
            self.variable = tk.StringVar(value=str(initial or 0))
            ttk.Spinbox(self.frame, textvariable=self.variable, from_=0, to=1000, width=8).pack(anchor="w")
        elif param["flag"]:
            self._flag(initial, check_label)
        else:
            self.active = tk.BooleanVar(value=param["required"] and not param["prompt"] or initial is not None)
            if not self.active.get() or not param["required"]:
                ttk.Checkbutton(header, text="指定する", variable=self.active).pack(side="right")
            self.entries = ttk.Frame(self.frame, style="Panel.TFrame")
            self.entries.pack(fill="x")
            for values in initial or [[]]:
                self.add(values)
            if self.repeat:
                ttk.Button(self.frame, text="＋ 値を追加", command=self.add).pack(anchor="w", pady=(4, 0))

    def _description(self, declaration):
        param = self.param
        names = [part["type"] for part in parts(param)]
        text = declaration + "  ·  " + " + ".join(names)
        for part in parts(param):
            if formats := part.get("formats"):
                text += "  ·  " + " / ".join(formats)
            if part.get("min") is not None or part.get("max") is not None:
                lower = part.get("min") if part.get("min") is not None else "下限なし"
                upper = part.get("max") if part.get("max") is not None else "上限なし"
                text += f"  ·  {lower} ～ {upper}"
        if self.repeat:
            text += "  ·  複数指定可"
        if param["dynamic_default"]:
            text += "  ·  既定値は実行時に決定"
        elif param["sensitive"]:
            text += "  ·  機密入力"
        elif param["default"] is not None:
            default = param["default"]
            text += "  ·  既定 " + (("有効" if default else "無効") if isinstance(default, bool) else str(default))
        elif not param["required"]:
            text += "  ·  既定値なし"
        if param["envvar"]:
            text += "  ·  " + ", ".join(param["envvar"] if isinstance(param["envvar"], list) else [param["envvar"]])
        if param["prompt"]:
            text += "  ·  省略時はCLIが入力を求めます"
        return text

    def _flag(self, initial, label):
        param = self.param
        if param["opposite"]:
            keys = ["既定値を使用", param["opts"][0], param["opposite"][0]]
            self.variable = tk.StringVar(value=initial or keys[0])
            ttk.Combobox(self.frame, state="readonly", values=keys, textvariable=self.variable, width=26).pack(anchor="w")
        else:
            self.variable = tk.BooleanVar(value=bool(initial))
            ttk.Checkbutton(self.frame, text=label or param["opts"][0] + " を指定",
                            variable=self.variable).pack(anchor="w")

    def add(self, initial=None):
        if initial is None:
            self.active.set(True)
        row_frame = ttk.Frame(self.entries, style="Panel.TFrame")
        row_frame.pack(fill="x", pady=2)
        variables = []
        for index, kind in enumerate(parts(self.param)):
            value = initial[index] if initial and index < len(initial) else ""
            variable = tk.StringVar(value=value)
            variables.append(variable)
            cell = ttk.Frame(row_frame, style="Panel.TFrame")
            cell.pack(side="left", fill="x", expand=True, padx=(0, 5))
            self._entry(cell, variable, kind)
            variable.trace_add("write", lambda *_: self.active.set(True))
        self.rows.append((row_frame, variables))
        if self.repeat:
            ttk.Button(row_frame, text="削除", width=5, command=lambda: self.remove(row_frame)).pack(side="right")
        scroll = self.frame
        while scroll is not None and not isinstance(scroll, ScrollFrame):
            scroll = scroll.master
        if scroll:
            scroll.bind_wheel(row_frame)

    def _entry(self, parent, variable, kind):
        field = kind["kind"]
        if choices := kind.get("choices"):
            widget = ttk.Combobox(parent, textvariable=variable, values=choices, state="readonly", width=13)
        elif field in ("IntParamType", "IntRange", "FloatParamType", "FloatRange") and not self.param["sensitive"]:
            widget = ttk.Spinbox(parent, textvariable=variable,
                                 from_=kind.get("min") if kind.get("min") is not None else -10**12,
                                 to=kind.get("max") if kind.get("max") is not None else 10**12,
                                 increment=1 if field.startswith("Int") else 0.1, width=13)
        else:
            widget = ttk.Entry(parent, textvariable=variable, show="●" if self.param["sensitive"] else "", width=12)
        widget.pack(side="left", fill="x", expand=True)
        if field in ("Path", "File", "FilePath", "DirectoryPath"):
            if kind.get("file_okay", True) and field != "DirectoryPath":
                ttk.Button(parent, text="ファイルを選ぶ",
                           command=lambda: self.pick(variable, kind, False)).pack(side="left", padx=(4, 0))
            if kind.get("dir_okay", field != "File") and field != "FilePath":
                ttk.Button(parent, text="フォルダを選ぶ",
                           command=lambda: self.pick(variable, kind, True)).pack(side="left", padx=(4, 0))

    def pick(self, variable, kind, directory):
        name = self.param["name"]
        command = " ".join(self.path)
        if directory:
            value = filedialog.askdirectory(parent=self.frame, mustexist=bool(kind.get("exists")))
        else:
            filters = [("すべて", "*.*")]
            extension = None
            if command == "apps install" and name == "package":
                filters.insert(0, ("IPAパッケージ", "*.ipa"))
            if "simulate-location" in self.path and name == "filename":
                filters.insert(0, ("GPXトラック", "*.gpx"))
            if command == SCREENSHOT or self.path[-1:] == ("screenshot",):
                filters.insert(0, ("PNG画像", "*.png"))
                extension = ".png"
            read = kind.get("exists") or kind.get("mode", "").startswith("r")
            save = not read and (kind.get("mode", "").startswith(("w", "a"))
                                 or name in ("out", "output") or name == "local_file" and self.path[-1:] == ("pull",))
            dialog = filedialog.asksaveasfilename if save else filedialog.askopenfilename
            value = dialog(parent=self.frame, filetypes=filters,
                           **({"defaultextension": extension} if save and extension else {}))
        if value:
            variable.set(str(Path(value)))

    def remove(self, row_frame):
        self.rows = [(frame, values) for frame, values in self.rows if frame != row_frame]
        row_frame.destroy()
        if not self.rows and not self.param["required"]:
            self.active.set(False)

    def read(self):
        param = self.param
        if param["count"]:
            return self.variable.get() or "0"
        if param["flag"]:
            value = self.variable.get()
            if param["opposite"]:
                return value if value != "既定値を使用" else None
            return param["opts"][0] if value else None
        if not self.active.get() or not self.rows:
            return None
        values = [[variable.get() for variable in row] for _, row in self.rows]
        if param["required"] and any(not item for row in values for item in row):
            return None
        return values


class Disclosure(ttk.Frame):
    def __init__(self, parent, label):
        super().__init__(parent, style="Panel.TFrame")
        self.label = label
        self.expanded = False
        self.button = ttk.Button(self, text=f"＋ {label}", command=self.toggle)
        self.button.pack(anchor="w")
        self.body = ttk.Frame(self, style="Panel.TFrame")

    def toggle(self):
        self.expanded = not self.expanded
        self.button.config(text=("− " if self.expanded else "＋ ") + self.label)
        if self.expanded:
            self.body.pack(fill="x", padx=(8, 0), pady=(6, 0))
        else:
            self.body.pack_forget()


class CommandForm:
    def __init__(self, scroll, nodes, initial):
        self.fields = {}
        self.scroll = scroll
        body = scroll.body
        leaf = nodes[-1]
        leaf_path = tuple(leaf["path"])
        leaf_fields = [p for p in leaf["params"] if "--help" not in p["opts"]]
        visible_option = {MIRROR: "remotepairing", WIFI_PAIR: "pair"}.get(" ".join(leaf_path))
        primary = [p for p in leaf_fields if p["required"] or not p["option"] or p["name"] == visible_option]
        if primary:
            box = ttk.LabelFrame(body, text="入力項目", padding=(14, 5))
            box.pack(fill="x", padx=1, pady=(2, 9))
            for param in primary:
                key = leaf_path, param["name"]
                self.fields[key] = Field(box, leaf_path, param, initial.get(key), brief=True)
        for node in nodes:
            path = tuple(node["path"])
            params = [param for param in node["params"]
                      if "--help" not in param["opts"] and not (path == leaf_path and param in primary)]
            if not params:
                continue
            if node is leaf and not primary and path == ():
                box = ttk.Frame(body, style="Panel.TFrame", padding=(2, 0))
                box.pack(fill="x")
            else:
                label = ("詳細設定" if path == leaf_path else title(path) if path else "共通オプション")
                section = Disclosure(body, label)
                section.pack(fill="x", pady=(4, 5))
                box = section.body
            for param in params:
                key = path, param["name"]
                self.fields[key] = Field(box, path, param, initial.get(key))
        scroll.canvas.yview_moveto(0)
        scroll.bind_wheel()

    def values(self):
        return {key: field.read() for key, field in self.fields.items()}
