# SPDX-License-Identifier: GPL-3.0-or-later
"""Windows desktop interface. All CLI and setup work happens off the Tk thread."""

from collections import deque
from dataclasses import dataclass, field
import importlib.metadata
from itertools import chain
import json
from math import ceil
import os
from pathlib import Path
import re
import socket
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import webbrowser

from .catalog import official_paths, preview
from .config import DOCS, PYTHON, REQUIREMENTS, ROOT, VERSION
from .forms import CommandForm, Disclosure, ScrollFrame
from .gps_route import CUSTOM_SPEED, RECORDED_SPEED, SPEED_PRESETS, route_distance, speed_for_mode
from .inputs import InputError, build_args, check_coordinates
from .map_view import LocationMap
from .operations import (
    CATEGORIES, GPS, LEGACY_GPS, MIRROR, QUICK, RELATED, WIFI_DISCOVERY, WIFI_PAIR,
    action_name, compatibility, guide, interactive, needs_confirmation, run_label, title, version_pair,
)
from .runner import CSI, Runner
from .utility_view import UtilityView

BACKGROUND, INK, MUTED, ACCENT = "#edf2f8", "#172a40", "#526781", "#195bc1"


@dataclass
class Result:
    job: object
    output: deque = field(default_factory=deque)
    size: int = 0
    stdout: list | None = None
    callback: object = None
    code: int | None = None


class MovementSpeed(ttk.Frame):
    def __init__(self, parent, on_change, *, recorded=False):
        super().__init__(parent, style="Panel.TFrame")
        self.options = {f"{name}（{speed:g} km/h）": name for name, speed in SPEED_PRESETS.items()}
        self.options[CUSTOM_SPEED] = CUSTOM_SPEED
        if recorded:
            self.options = {RECORDED_SPEED: RECORDED_SPEED, **self.options}
        ttk.Label(self, text="移動モード", style="Panel.TLabel").pack(anchor="w")
        self.selected = ttk.Combobox(self, state="readonly", values=list(self.options))
        self.selected.current(0)
        self.selected.pack(fill="x", pady=(2, 5))
        self.custom = tk.StringVar(value="4.5")
        self.speed_row = ttk.Frame(self, style="Panel.TFrame")
        ttk.Entry(self.speed_row, textvariable=self.custom, width=9).pack(side="left")
        ttk.Label(self.speed_row, text="km/h（0.1〜300）", style="Panel.TLabel").pack(side="left", padx=6)

        def changed(_event=None):
            if self.selected.get() == CUSTOM_SPEED:
                self.speed_row.pack(anchor="w", pady=(0, 4))
            else:
                self.speed_row.pack_forget()
            on_change()

        self.selected.bind("<<ComboboxSelected>>", changed)
        self.custom.trace_add("write", lambda *_: on_change())

    def kmh(self):
        return speed_for_mode(self.options[self.selected.get()], self.custom.get())


class Panel(tk.Tk):
    def __init__(self, *, auto_start=True, online_maps=True):
        super().__init__()
        self.title("iOSパネル")
        self.geometry("1250x800")
        self.minsize(960, 680)
        self.configure(background=BACKGROUND)
        self.runner = Runner()
        self.results = {}
        self.active_result = None
        self.devices = {}
        self.gps_sessions = {}
        self.busy = {}
        self.installed = False
        self.nodes = {tuple(row["path"]): row for row in preview()}
        self.online_maps = online_maps
        self.drafts = {}
        self.operation_history = []
        self.status = tk.StringVar(value=f"公式一覧 {len(official_paths())} 件 · セットアップ待ち")
        self.device = tk.StringVar(value="端末未接続")
        self.location = tk.StringVar(value="待機中")
        self.working_result = tk.StringVar(value="実行結果")
        self._style()
        self._layout()
        self.after(50, self._poll)
        self.protocol("WM_DELETE_WINDOW", self._close)
        if auto_start:
            self.after(100, self.load_catalog)

    def _style(self):
        self.option_add("*Font", ("Yu Gothic UI", 10))
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", background=BACKGROUND, foreground=INK, font=("Yu Gothic UI", 10))
        style.configure("TButton", padding=(10, 5), background="#ffffff")
        style.map("TButton", background=[("active", "#dce9fb")])
        style.configure("Accent.TButton", background=ACCENT, foreground="white")
        style.map("Accent.TButton", background=[("active", "#144da4"), ("disabled", "#89a8cf")])
        style.configure("Header.TFrame", background="#152a47")
        style.configure("Brand.TLabel", background="#152a47", foreground="white", font=("Yu Gothic UI", 20, "bold"))
        style.configure("Header.TLabel", background="#152a47", foreground="#c9d9f2")
        style.configure("Panel.TFrame", background="white")
        style.configure("Panel.TLabel", background="white", foreground=INK)
        style.configure("Title.TLabel", background="white", foreground=INK, font=("Yu Gothic UI", 14, "bold"))
        style.configure("PageTitle.TLabel", background="white", foreground=INK, font=("Yu Gothic UI", 20, "bold"))
        style.configure("Card.TFrame", background="#edf3fb")
        style.configure("CardTitle.TLabel", background="#edf3fb", foreground=INK, font=("Yu Gothic UI", 13, "bold"))
        style.configure("Action.TButton", anchor="w")
        style.configure("Field.TLabel", background=BACKGROUND, foreground=INK, font=("Yu Gothic UI", 10, "bold"))
        style.configure("Meta.TLabel", foreground=MUTED)
        style.configure("Warning.TLabel", foreground="#89550b")
        style.configure("TNotebook.Tab", padding=(12, 7))
        style.configure("Treeview", rowheight=30, background="white", fieldbackground="white")
        style.map("Treeview", background=[("selected", "#d8e8ff")], foreground=[("selected", INK)])

    def _layout(self):
        header = ttk.Frame(self, style="Header.TFrame", padding=(18, 12))
        header.pack(fill="x")
        ttk.Label(header, text="iOSパネル", style="Brand.TLabel").pack(side="left")
        ttk.Label(header, textvariable=self.status, style="Header.TLabel", padding=(16, 0)).pack(side="left")
        self.result_button = ttk.Button(header, text="実行結果", command=self._toggle_output)
        self.result_button.pack(side="right", padx=(8, 0))
        ttk.Button(header, text="接続を更新", command=self.refresh).pack(side="right")
        self.devices_box = ttk.Combobox(header, textvariable=self.device, state="readonly", width=31)
        self.devices_box.pack(side="right", padx=(8, 8))
        self.devices_box.bind("<<ComboboxSelected>>", lambda _event: self._update_compatibility())

        self.split = ttk.Panedwindow(self, orient="vertical")
        self.split.pack(fill="both", expand=True, padx=12, pady=10)
        self.tabs = ttk.Notebook(self.split)
        self.split.add(self.tabs, weight=5)
        self._home_tab()
        self._all_tab()
        self._gps_tab()
        self._utilities_tab()
        self._operation_tab()
        self._setup_tab()
        self.output_pane = self._output_pane(self.split)
        self.output_visible = False

    def _new_tab(self, name):
        page = ttk.Frame(self.tabs, style="Panel.TFrame")
        self.tabs.add(page, text=name)
        return page

    def _home_tab(self):
        self.home_page = self._new_tab("ホーム")
        scroll = ScrollFrame(self.home_page)
        scroll.pack(fill="both", expand=True, padx=20, pady=16)
        body = scroll.body
        header = ttk.Frame(body, style="Panel.TFrame")
        header.pack(fill="x", pady=(0, 10))
        ttk.Label(header, text="iPhone・iPadの管理", style="PageTitle.TLabel").pack(side="left")
        ttk.Button(header, text="位置情報の地図を開く", style="Accent.TButton",
                   command=lambda: self.tabs.select(self.gps_page)).pack(side="right", padx=(8, 0))
        ttk.Button(header, text="すべての機能", command=self._show_all).pack(side="right")
        ttk.Button(header, text="便利ツール", command=self._show_utilities).pack(side="right", padx=(0, 8))
        self.home_setup = ttk.Frame(body, padding=(10, 7))
        self.home_setup.pack(fill="x", pady=(0, 10))
        ttk.Label(self.home_setup, text="初めて使うときは、セットアップで端末操作ライブラリを準備します。").pack(side="left")
        ttk.Button(self.home_setup, text="セットアップへ",
                   command=lambda: self.tabs.select(self.setup_page)).pack(side="right")
        cards = ttk.Frame(body, style="Panel.TFrame")
        cards.pack(fill="both", expand=True)
        for column in range(3):
            cards.columnconfigure(column, weight=1, uniform="home-card")
        for index, (name, commands) in enumerate(QUICK.items()):
            y, x = divmod(index, 3)
            card = ttk.Frame(cards, style="Card.TFrame", padding=(13, 10))
            card.grid(row=y, column=x, sticky="nsew", padx=(0, 9) if x < 2 else 0, pady=(0, 9))
            ttk.Label(card, text=name, style="CardTitle.TLabel").pack(anchor="w", pady=(0, 4))
            for label, command in commands:
                ttk.Button(card, text=label, style="Action.TButton",
                           command=lambda path=tuple(command.split()): self.open_operation(path)).pack(fill="x", pady=2)
        scroll.bind_wheel()

    def _utilities_tab(self):
        self.utilities_page = self._new_tab("便利ツール")
        self.utilities = UtilityView(self.utilities_page, self)
        self.utilities.pack(fill="both", expand=True)

    def _show_utilities(self, tool=None):
        self.tabs.select(self.utilities_page)
        if tool:
            self.utilities.select(tool)

    def _all_tab(self):
        self.all_page = self._new_tab("機能一覧")
        page = ttk.Frame(self.all_page, style="Panel.TFrame", padding=17)
        page.pack(fill="both", expand=True)
        ttk.Label(page, text="すべての機能", style="PageTitle.TLabel").pack(anchor="w", pady=(0, 8))
        toolbar = ttk.Frame(page, style="Panel.TFrame")
        toolbar.pack(fill="x", pady=(0, 8))
        ttk.Label(toolbar, text="検索", style="Panel.TLabel").pack(side="left", padx=(0, 7))
        self.query = tk.StringVar()
        self.search = ttk.Entry(toolbar, textvariable=self.query, width=36)
        self.search.pack(side="left", fill="x", expand=True, padx=(0, 12))
        ttk.Label(toolbar, text="カテゴリ", style="Panel.TLabel").pack(side="left", padx=(0, 6))
        self.catalog_categories = {"すべて": None, **{label: key for key, label in CATEGORIES.items()}}
        self.category = ttk.Combobox(toolbar, values=list(self.catalog_categories), state="readonly", width=23)
        self.category.set("すべて")
        self.category.pack(side="left", padx=(0, 10))
        self.category.bind("<<ComboboxSelected>>", lambda _event: self._fill_tree())
        self.open_button = ttk.Button(toolbar, text="機能を開く", style="Accent.TButton",
                                      command=self._open_selection, state="disabled")
        self.open_button.pack(side="right")
        tree_area = ttk.Frame(page)
        tree_area.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(tree_area, columns=("cli",), show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="機能名")
        self.tree.heading("cli", text="CLI名")
        self.tree.column("#0", minwidth=240, width=470, stretch=True)
        self.tree.column("cli", minwidth=190, width=410, stretch=True)
        scrollbar = ttk.Scrollbar(tree_area, command=self.tree.yview)
        scrollbar.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda _event: self._enable_open())
        self.tree.bind("<Double-1>", self._open_tree_row)
        self.tree.bind("<Return>", self._open_selection)
        self.search.bind("<Return>", self._open_selection)
        self.query.trace_add("write", lambda *_: self._fill_tree())
        self.match_count = ttk.Label(page, style="Panel.TLabel", foreground=MUTED)
        self.match_count.pack(anchor="w", pady=(5, 0))
        self._fill_tree()

    def _show_all(self):
        self.tabs.select(self.all_page)
        self.search.focus_set()

    def _fill_tree(self):
        query = self.query.get().casefold().split()
        previous = self.tree.selection()
        opened = {iid for iid in self._tree_ids if self.tree.exists(iid) and self.tree.item(iid, "open")} if hasattr(self, "_tree_ids") else set()
        self.tree.delete(*self.tree.get_children())
        self._tree_ids = set()
        matches = set()
        category = self.catalog_categories[self.category.get()]
        for path, node in self.nodes.items():
            if category and path[:1] != (category,):
                continue
            fields = " ".join(" ".join(param["opts"] + [param["name"], param["help"]]) for param in node["params"])
            label = f"{title(path)} {' '.join(path)} {guide(path)} {node['help']} {fields}".casefold()
            if all(term in label for term in query):
                matches.add(path)
        visible = {path[:count] for path in matches for count in range(len(path) + 1)}
        for path in sorted(visible, key=lambda key: (len(key), key)):
            if not path and category:
                continue
            identifier = " ".join(path) or "@"
            parent = " ".join(path[:-1]) if len(path) > 1 else ""
            self.tree.insert(parent, "end", iid=identifier, text=action_name(path), values=(" ".join(path),),
                             open=bool(query or category) or identifier in opened)
            self._tree_ids.add(identifier)
        if previous:
            previous_path = () if previous[0] == "@" else tuple(previous[0].split())
            if previous_path in matches and self.tree.exists(previous[0]):
                self.tree.selection_set(previous[0])
        self._matches = sorted(path for path in matches if not self.nodes[path]["group"])
        self.match_count.config(text=f"{len(self._matches)} 件　機能名やCLI名で検索できます。ダブルクリックでも機能を開けます。")
        self._enable_open()

    def _enable_open(self):
        self.open_button.config(state="normal" if self.tree.selection() or len(self._matches) == 1 else "disabled")

    def _open_tree_row(self, event):
        key = self.tree.identify_row(event.y)
        if key and not self.tree.get_children(key):
            self.open_operation(() if key == "@" else tuple(key.split()))
            return "break"

    def _open_selection(self, _event=None):
        if selected := self.tree.selection():
            self.open_operation(() if selected[0] == "@" else tuple(selected[0].split()))
        elif len(self._matches) == 1:
            self.open_operation(self._matches[0])
        return "break"

    def _chain(self, path):
        return [self.nodes[path[:index]] for index in range(len(path) + 1)]

    def _operation_tab(self):
        self.operation_page = self._new_tab("機能画面")
        page = ttk.Frame(self.operation_page, style="Panel.TFrame", padding=(20, 14))
        page.pack(fill="both", expand=True)
        nav = ttk.Frame(page, style="Panel.TFrame")
        nav.pack(fill="x", pady=(0, 8))
        ttk.Button(nav, text="‹ 戻る", command=self._back_operation).pack(side="left")
        category = ttk.Label(nav, style="Panel.TLabel", foreground=MUTED)
        category.pack(side="left", padx=9)
        heading = ttk.Label(page, style="PageTitle.TLabel", wraplength=850)
        heading.pack(anchor="w")
        description = ttk.Label(page, style="Panel.TLabel", wraplength=850)
        description.pack(anchor="w", pady=(4, 6))
        support = ttk.Label(page, style="Panel.TLabel", foreground=MUTED, wraplength=850)
        support.pack(anchor="w", pady=(0, 6))
        related = ttk.Frame(page, style="Panel.TFrame")
        related.pack(fill="x", pady=(0, 5))
        controls = ttk.Frame(page, padding=(9, 7))
        controls.pack(side="bottom", fill="x")
        scroll = ScrollFrame(page)
        scroll.pack(fill="both", expand=True)
        self.operation = {"category": category, "heading": heading, "description": description,
                          "support": support, "related": related, "controls": controls,
                          "scroll": scroll, "path": None, "form": None}
        self.operation_origin = str(self.all_page)
        self.tabs.hide(self.operation_page)

    def _remember_inputs(self):
        form = self.operation["form"]
        if form is not None:
            self.drafts[self.operation["path"]] = {
                key: value for key, field in form.fields.items()
                if not field.param["sensitive"] and (value := field.read()) is not None
            }

    def open_operation(self, path, *, preset=None):
        current = self.tabs.select()
        old = self.operation["path"]
        self._remember_inputs()
        if current != str(self.operation_page):
            self.operation_origin = current
            self.operation_history.clear()
        elif old is not None and old != path:
            self.operation_history.append(old)
        self.tabs.add(self.operation_page, text="機能画面")
        self.tabs.select(self.operation_page)
        self._render_operation(path, preset=preset)

    def _back_operation(self):
        self._remember_inputs()
        if self.operation_history:
            self._render_operation(self.operation_history.pop())
        else:
            self.tabs.select(self.operation_origin)
            self.tabs.hide(self.operation_page)

    def _render_operation(self, path, *, preset=None):
        view = self.operation
        view["path"] = path
        view["form"] = None
        body = view["scroll"].body
        for container in (view["controls"], body, view["related"]):
            for child in container.winfo_children():
                child.destroy()
        command = " ".join(path)
        view["category"].config(text=CATEGORIES.get(path[0], path[0]) if path else "共通オプション")
        view["heading"].config(text=action_name(path))
        hint = guide(path) or (title(path) if len(path) > 2 else "")
        view["description"].config(text=hint)
        view["support"].config(text=compatibility(path, self.device_version()))
        for related in RELATED.get(command, ()):
            other = tuple(related.split())
            ttk.Button(view["related"], text=action_name(other),
                       command=lambda p=other: self.open_operation(p)).pack(side="left", padx=(0, 5))
        if command.startswith((GPS + " ", LEGACY_GPS + " ")):
            ttk.Button(view["related"], text="位置情報の地図を開く",
                       command=lambda: self.tabs.select(self.gps_page)).pack(side="left", padx=(0, 5))
        options = view["controls"]
        unavailable = self.nodes.get(path, {}).get("unavailable")
        usable = path in self.nodes and self.installed and not unavailable
        if not usable:
            if not self.installed:
                ttk.Label(body, text="端末で実行するには、初回セットアップが必要です。",
                          style="Panel.TLabel", padding=(2, 10)).pack(anchor="w")
                ttk.Button(options, text="セットアップへ", style="Accent.TButton",
                           command=lambda: self.tabs.select(self.setup_page)).pack(side="left")
            else:
                ttk.Label(body, text=unavailable or "この操作は現在のCLIから読み込めません。",
                          style="Panel.TLabel", wraplength=790, padding=(2, 10)).pack(anchor="w")
            self._technical_details(body, path)
            view["scroll"].canvas.yview_moveto(0)
            view["scroll"].bind_wheel()
            return
        rows = self._chain(path)
        node = rows[-1]
        initial = dict(self.drafts.get(path, {}))
        initial.update(preset or {})
        if command == "afc ls":
            initial.setdefault((path, "remote_file"), [["/"]])
        if not any(param["required"] or not param["option"] for param in node["params"]):
            if node["invoke"]:
                ttk.Label(body, text="そのまま実行できます。追加の設定は必要に応じて開いてください。",
                          style="Panel.TLabel", padding=(2, 6)).pack(anchor="w")
        view["form"] = CommandForm(view["scroll"], rows, initial)
        terminal = tk.BooleanVar(value=interactive(path))
        raw = tk.BooleanVar()
        if node["invoke"] or path == ():
            ttk.Button(options, style="Accent.TButton", text=run_label(path),
                       command=lambda: self._run_form(terminal.get(), raw.get())).pack(side="left")
        if command == MIRROR:
            ttk.Button(options, text="ミラーリングを停止", command=self.stop_mirror).pack(side="left", padx=5)
            pairing_path = tuple(WIFI_PAIR.split())
            ttk.Button(view["related"], text="Wi-Fi接続を登録（USB）",
                       command=lambda: self.open_operation(pairing_path, preset={(pairing_path, "pair"): "--pair"})
                       ).pack(side="left", padx=(0, 5))
            discovery_path = tuple(WIFI_DISCOVERY.split())
            ttk.Button(view["related"], text="Wi-Fi検出を確認",
                       command=lambda: self.open_operation(discovery_path, preset={(discovery_path, "timeout"): [["10"]]}),
                       ).pack(side="left", padx=(0, 5))
        self._technical_details(body, path, node["help"], terminal, raw)
        view["scroll"].bind_wheel()

    def _technical_details(self, parent, path, help_text="", terminal=None, raw=None):
        details = Disclosure(parent, "CLI名・ヘルプ")
        details.pack(fill="x", pady=4)
        ttk.Label(details.body, text=" ".join(("pymobiledevice3", *path)), style="Meta.TLabel").pack(anchor="w")
        if help_text.strip():
            ttk.Label(details.body, text=help_text.strip(), style="Meta.TLabel", wraplength=800, justify="left").pack(anchor="w")
        bar = ttk.Frame(details.body, style="Panel.TFrame")
        bar.pack(fill="x", pady=5)
        if terminal is not None:
            ttk.Checkbutton(bar, text="対話ウィンドウで実行", variable=terminal).pack(side="left")
            ttk.Checkbutton(bar, text="標準出力をファイルに直接保存", variable=raw).pack(side="left", padx=8)
            ttk.Button(bar, text="CLIヘルプを表示",
                       command=lambda: self._run_form(False, False, True)).pack(side="left", padx=5)
        documentation = DOCS + "/cli/" + (path[0] + "/" if path else "")
        ttk.Button(bar, text="公式リファレンス", command=lambda: webbrowser.open(documentation)).pack(side="right")

    def _setup_tab(self):
        page = self._new_tab("セットアップ")
        self.setup_page = page
        ttk.Label(page, text=f"pymobiledevice3 {VERSION}", style="Title.TLabel", padding=(16, 10)).pack(anchor="w")
        lines = (
            "「セットアップ」でアプリ専用のPython環境に指定版をインストールします。初回はインターネット接続が必要です。",
            "AppleのUSBドライバーはiTunes for Windowsなどが提供します。接続した端末がAppleのソフトで見えるか確認してください。",
            "iPhone・iPadのロックを解除し、「このコンピュータを信頼しますか？」で「信頼」を押します。",
            "画面や位置情報の開発者機能には、端末の「設定 → プライバシーとセキュリティ → デベロッパモード」が必要な場合があります。",
            "iOS 17.0〜17.3のWindowsでは、開発者機能にドライバーと管理者権限のトンネルが必要です。診断ボタンで状況を確認できます。",
        )
        for line in lines:
            ttk.Label(page, text=line, style="Panel.TLabel", wraplength=950, padding=(16, 4)).pack(anchor="w")
        controls = ttk.Frame(page, padding=(16, 10), style="Panel.TFrame")
        controls.pack(fill="x")
        for label, action in [
            ("セットアップ", self.setup), ("CLI一覧を再読込", self.load_catalog),
            ("AppleのUSB案内", lambda: webbrowser.open(DOCS + "/installation/")),
            ("管理者として開く", self.elevate), ("公式リファレンス", lambda: webbrowser.open(DOCS + "/cli/")),
        ]:
            ttk.Button(controls, text=label, command=action).pack(side="left", padx=(0, 6))
        self.audit_text = ttk.Label(page, text=f"照合先の公式コマンドは {len(official_paths())} 件です。",
                                    style="Panel.TLabel", padding=(16, 6), wraplength=950)
        self.audit_text.pack(anchor="w")

    def _output_pane(self, parent):
        page = ttk.Frame(parent, padding=(4, 6))
        toolbar = ttk.Frame(page)
        toolbar.pack(fill="x")
        self.jobs_list = ttk.Combobox(toolbar, state="readonly", textvariable=self.working_result, width=42)
        self.jobs_list.pack(side="left", fill="x", expand=True)
        self.jobs_list.bind("<<ComboboxSelected>>", self._switch_result)
        ttk.Button(toolbar, text="停止", command=self.stop).pack(side="left", padx=5)
        ttk.Button(toolbar, text="ログを保存", command=self.save_log).pack(side="left")
        area = ttk.Frame(page)
        area.pack(fill="both", expand=True, pady=5)
        self.output = tk.Text(area, height=7, background="#14253d", foreground="#e6f0ff", insertbackground="white",
                              font=("Yu Gothic UI", 10), wrap="word", borderwidth=0, padx=9, pady=7, state="disabled")
        scrollbar = ttk.Scrollbar(area, command=self.output.yview)
        scrollbar.pack(side="right", fill="y")
        self.output.configure(yscrollcommand=scrollbar.set)
        self.output.pack(fill="both", expand=True)
        bar = ttk.Frame(page)
        bar.pack(fill="x")
        ttk.Label(bar, text="通常の応答（機密入力は対話ウィンドウ）").pack(side="left", padx=(0, 6))
        self.response = ttk.Entry(bar)
        self.response.pack(side="left", fill="x", expand=True)
        self.response.bind("<Return>", lambda _event: self.send_input())
        ttk.Button(bar, text="応答を送信", command=self.send_input).pack(side="left", padx=5)
        ttk.Button(bar, text="入力終了", command=lambda: self.send_input(eof=True)).pack(side="left")
        return page

    def _toggle_output(self):
        self._show_output(not self.output_visible)

    def _show_output(self, shown=True):
        if shown == self.output_visible:
            return
        self.output_visible = shown
        if shown:
            self.split.add(self.output_pane, weight=1)
            self.result_button.config(text="結果を閉じる")
            self.after_idle(lambda: self.split.sashpos(0, max(340, self.split.winfo_height() - 185))
                            if self.output_visible else None)
        else:
            self.split.forget(self.output_pane)
            self.result_button.config(text="実行結果")

    def selected_device(self):
        return self.devices.get(self.device.get())

    def device_version(self):
        device = self.selected_device()
        return device[1].get("ProductVersion") if device else None

    def _update_compatibility(self):
        view = self.operation
        if view["path"] is not None:
            view["support"].config(text=compatibility(view["path"], self.device_version()))

    def setup(self):
        if self.busy.get("setup") or self.busy.get("catalog"):
            return
        if not PYTHON.exists():
            messagebox.showinfo("Pythonの準備", "先に Start-iOS-Panel.cmd からPythonのセットアップを開いてください。", parent=self)
            return
        self.busy["setup"] = self._job("依存パッケージのセットアップ", [
            str(PYTHON), "-m", "pip", "--disable-pip-version-check", "install", "-r", str(REQUIREMENTS),
        ], callback=self._setup_finished)

    def _setup_finished(self, result):
        self.busy.pop("setup", None)
        if result.code == 0:
            self.load_catalog()
        else:
            self.status.set("セットアップに失敗 · 実行結果を確認")

    def load_catalog(self):
        if self.busy.get("setup") or self.busy.get("catalog"):
            return
        if not PYTHON.exists():
            return
        if Path(sys.prefix).resolve() == PYTHON.parent.parent.resolve():
            try:
                importlib.metadata.version("pymobiledevice3")
            except importlib.metadata.PackageNotFoundError:
                return
        self.status.set("CLI一覧を読み込み中")
        self.busy["catalog"] = self._job("CLIの構造を読み込み", [
            str(PYTHON), "-m", "ios_panel.catalog",
        ], collect=True, callback=self._loaded, present=False)

    def _loaded(self, result):
        self.busy.pop("catalog", None)
        try:
            if result.code:
                raise ValueError("CLIの読み込みに失敗しました。セットアップを実行し、実行結果を確認してください。")
            catalog = decode_json("".join(result.stdout))
            audit = catalog["audit"]
        except (ValueError, KeyError, TypeError) as error:
            self.status.set("CLI一覧を読み込めません")
            self.audit_text.config(text=str(error))
            self.tabs.select(self.setup_page)
            self._activate_result(result)
            return
        self.nodes = {tuple(row["path"]): row for row in catalog["nodes"]}
        missing_context = {tuple(item["path"]): item["error"] for item in catalog["errors"] if item["path"]}
        for fallback in preview():
            path = tuple(fallback["path"])
            if path in self.nodes:
                continue
            reasons = [message for parent, message in missing_context.items() if path[:len(parent)] == parent]
            fallback["unavailable"] = "この環境のCLIから操作を読み取れませんでした。 " + " ".join(reasons)
            self.nodes[path] = fallback
        self.installed = True
        self.home_setup.pack_forget()
        different = bool(catalog["errors"] or audit["documented_missing"] or audit["documented_extra"]
                         or audit["missing"] or audit["extra"])
        self.status.set(f"pymobiledevice3 {VERSION} · {audit['gui_leaves']} 件" + (" · 差分あり" if different else " · 公式と一致"))
        self.audit_text.config(text=(
            f"公式資料 {audit['documented_leaves']} 件 ／ CLI自己集計 {audit['upstream_leaves']} 件 ／"
            f" GUI {audit['gui_leaves']} 件。操作グループ {audit['gui_groups']} 件。"
            + (" 詳細な差分は実行結果に表示しました。" if different else " 差分はありません。")
        ))
        self._append(result, self.audit_text.cget("text") + "\n")
        for value in [*catalog["errors"], *(audit[key] for key in ("missing", "extra", "documented_missing", "documented_extra"))]:
            if value:
                self._append(result, str(value) + "\n")
        self._fill_tree()
        if self.operation["path"] is not None:
            self._remember_inputs()
            self._render_operation(self.operation["path"])
        self.refresh(present=False)

    def refresh(self, *, present=True):
        if not self.installed:
            self.tabs.select(self.setup_page)
            return
        if self.busy.get("devices"):
            return
        self.busy["devices"] = self._job("USB接続を確認", ["--no-color", "usbmux", "list", "--usb"],
                                        cli=True, collect=True, present=present,
                                        callback=lambda result: self._devices_loaded(result, present=present))

    def _devices_loaded(self, result, simple=False, present=True):
        self.busy.pop("devices", None)
        old = self.selected_device()
        if result.code and not simple and not result.job.stopping.is_set():
            self.busy["devices"] = self._job("USB端末IDを確認", ["--no-color", "usbmux", "list", "--usb", "--simple"],
                                            cli=True, collect=True, present=present,
                                            callback=lambda report: self._devices_loaded(report, simple=True, present=present))
            return
        if result.code:
            devices = []
        else:
            try:
                devices = decode_json("".join(result.stdout))
            except ValueError:
                self._append(result, "端末一覧の形式を読み取れませんでした。\n")
                devices = []
        self.devices = {}
        for device in devices:
            if simple and isinstance(device, str):
                device = {"Identifier": device}
            if not isinstance(device, dict):
                continue
            identifier = device.get("Identifier") or device.get("UniqueDeviceID")
            if identifier:
                label = f"{device.get('DeviceName') or device.get('ProductType') or 'USB端末'}  ·  {device.get('ProductVersion') or 'OS不明'}  ·  {identifier[-7:]}"
                self.devices[label] = (identifier, device)
        self.devices_box["values"] = list(self.devices)
        self.device.set(next((key for key, val in self.devices.items() if old and val[0] == old[0]),
                             next(iter(self.devices), "端末なし")))
        self._update_compatibility()

    def _run_form(self, terminal, raw, help_only=False):
        view = self.operation
        path = view["path"]
        if help_only:
            self._job("CLIヘルプ · " + (title(path)), ["--no-color", *path, "--help"], cli=True)
            return
        rows = self._chain(path)
        values = view["form"].values()
        selected = self.selected_device()
        target = selected[0] if selected else None
        target_label = self.device.get() if selected else "未指定"
        explicit = {}
        for row in rows:
            key = tuple(row["path"])
            for param in row["params"]:
                value = values.get((key, param["name"]))
                for flag in param["opts"] + param["opposite"]:
                    if value is not None and flag in ("--udid", "--serial", "--rsd", "--tunnel", "--ecid"):
                        explicit[flag] = value[0]
        for key in ("--ecid", "--rsd", "--tunnel", "--udid", "--serial"):
            if key in explicit:
                text = " ".join(explicit[key])
                if text and (key not in ("--udid", "--serial") or text != target):
                    target_label = f"{key} {text}"
                elif not text and key == "--tunnel":
                    target_label = "トンネル内で対話選択"
                break
        if explicit.get("--rsd") or explicit.get("--tunnel"):
            target = None
        mirror = " ".join(path) == MIRROR
        mirror_override = mirror and any(values.get((path, param["name"])) is not None
                                         and set(param["opts"]) & {"--bind", "--http-port", "--https"}
                                         for param in rows[-1]["params"])
        if mirror and not mirror_override:
            if existing := self.busy.get("mirror"):
                self._activate_result(existing)
                return
            port = 0
            try:
                with socket.socket() as local:
                    local.bind(("127.0.0.1", 0))
                    port = local.getsockname()[1]
            except OSError as error:
                self._dialog_error(str(error))
                return
            for param in rows[-1]["params"]:
                if "--http-port" in param["opts"]:
                    values[path, param["name"]] = [[str(port)]]
                if "--bind" in param["opts"]:
                    values[path, param["name"]] = [["127.0.0.1"]]
                if "--https" in param["opts"]:
                    values[path, param["name"]] = None
        else:
            port = 0
        if path and path[0] == "restore" and path[-1] == "update" and not explicit.get("--ecid"):
            self._dialog_error("OS更新・消去の対象を確定するため、フォームに端末のECIDを指定してください。"
                               "通常モードでは端末情報の UniqueChipID で確認できます。")
            return
        try:
            argv, secrets = build_args(rows, values)
        except InputError as error:
            self._dialog_error(str(error))
            return
        for row in rows:
            for param in row["params"]:
                if param["sensitive"] and param["envvar"]:
                    keys = param["envvar"] if isinstance(param["envvar"], list) else [param["envvar"]]
                    secrets.extend(os.environ[key] for key in keys if os.environ.get(key))
        if not argv or not path and not any("completion" in arg for arg in argv):
            argv.append("--help")
        confirm = needs_confirmation(path) or "--erase" in argv
        if confirm:
            strict_target = path[-1] in ("erase-device", "restore", "uninstall", "update", "clear-passcode")
            if strict_target and (target_label in ("未指定", "トンネル内で対話選択") or explicit.get("--tunnel") == [""]):
                self._dialog_error("実行前に、画面上部の端末またはフォームの接続先を明示してください。")
                return
            details = "\n".join(str(item) for item in argv if item not in secrets)
            if len(details) > 500:
                details = details[:500] + "…"
            if not messagebox.askyesno("実行前の確認", f"操作　{title(path)}\n対象　{target_label}\n\n{details}\n\n実行しますか？",
                                       parent=self, icon="warning", default="no"):
                return
        prompt = any(field.param["prompt"] and values.get(key) is None for key, field in view["form"].fields.items())
        if prompt:
            terminal = True
        raw_file = None
        if raw:
            if terminal or secrets:
                self._dialog_error("対話ウィンドウや機密入力と、標準出力の直接保存は同時に指定できません。")
                return
            raw_file = filedialog.asksaveasfilename(parent=self, title="標準出力をバイト列のまま保存")
            if not raw_file:
                return
        env = self._target_env(target, strict=confirm)
        if mirror and sys.platform == "win32":
            env["IOS_PANEL_COMPATIBLE_MIRROR"] = "1"
        mode = self._job(title(path), argv, cli=True, terminal=terminal, raw=raw_file, secrets=secrets,
                         env=env,
                         callback=self._mirror_done if port else None)
        if port:
            self.busy["mirror"] = mode
            threading.Thread(target=self._wait_mirror, args=(mode.job, port), daemon=True).start()

    def _target_env(self, target, strict=False):
        env = {"PYMOBILEDEVICE3_UDID": target} if target else {}
        if target or strict:
            env.update({key: "" for key in ("PYMOBILEDEVICE3_TUNNEL", "PYMOBILEDEVICE3_REMOTEPAIRING",
                                             "PYMOBILEDEVICE3_RECONNECT_ANY")})
        return env

    def stop_mirror(self):
        if result := self.busy.get("mirror"):
            self._activate_result(result)
            self.stop()

    def _mirror_done(self, result):
        self.busy.pop("mirror", None)

    def _wait_mirror(self, job, port):
        for _ in range(240):
            if job.stopping.wait(0.25) or (job.process and job.process.poll() is not None):
                return
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                    self.runner.events.put((job, "browser", f"http://127.0.0.1:{port}/"))
                return
            except OSError:
                continue
        self.runner.events.put((job, "stderr", "ブラウザ表示の準備を待っています。起動先は実行結果に表示されます。\n"))

    def _gps_tab(self):
        self.gps_page = self._new_tab("位置情報")
        page = ttk.Frame(self.gps_page, padding=(18, 13), style="Panel.TFrame")
        page.pack(fill="both", expand=True)
        heading = ttk.Frame(page, style="Panel.TFrame")
        heading.pack(fill="x", pady=(0, 7))
        ttk.Label(heading, text="位置情報のシミュレーション", style="PageTitle.TLabel").pack(side="left")
        ttk.Button(heading, text="開発者モードを確認",
                   command=lambda: self.open_operation(("amfi", "developer-mode-status"))).pack(side="right")
        ttk.Button(heading, text="GPXを作成・編集",
                   command=lambda: self._show_utilities("gpxstudio")).pack(side="right", padx=(0, 6))
        ttk.Label(page, text="地図をクリックして地点を指定できます。ドラッグで地図を移動し、ホイールで拡大・縮小します。",
                  style="Panel.TLabel").pack(anchor="w", pady=(0, 8))
        main = ttk.Frame(page, style="Panel.TFrame")
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(0, weight=1)
        self.gps_map = LocationMap(main, self._map_pick, online=self.online_maps)
        self.gps_map.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        sidebar = ttk.Frame(main, style="Panel.TFrame", width=322)
        sidebar.grid(row=0, column=1, sticky="nsew")
        sidebar.pack_propagate(False)

        self.gps_modes = ttk.Notebook(sidebar)
        self.gps_modes.pack(fill="both", expand=True)
        self.point_mode = ttk.Frame(self.gps_modes, style="Panel.TFrame", padding=12)
        self.map_route_mode = ttk.Frame(self.gps_modes, style="Panel.TFrame")
        self.gpx_mode = ttk.Frame(self.gps_modes, style="Panel.TFrame")
        self.gps_modes.add(self.point_mode, text="地点を指定")
        self.gps_modes.add(self.map_route_mode, text="ルート移動")
        self.gps_modes.add(self.gpx_mode, text="GPXを再生")
        self.map_route_points = []
        self.map_distance_m = 0.0
        self.gpx_track = None
        self.latitude = tk.StringVar()
        self.longitude = tk.StringVar()
        self.gpx = tk.StringVar()
        self.gpx_jitter = tk.StringVar(value="0")
        self.gpx_fast = tk.BooleanVar()
        for label, variable in (("緯度（−90 ～ 90）", self.latitude), ("経度（−180 ～ 180）", self.longitude)):
            ttk.Label(self.point_mode, text=label, style="Panel.TLabel").pack(anchor="w")
            ttk.Entry(self.point_mode, textvariable=variable).pack(fill="x", pady=(2, 9))
            variable.trace_add("write", lambda *_: self._sync_marker())
        ttk.Button(self.point_mode, text="入力した座標を地図に表示", command=self._focus_gps).pack(fill="x", pady=(0, 7))
        ttk.Button(self.point_mode, text="この地点でシミュレーション開始", style="Accent.TButton",
                   command=lambda: self._start_gps("point")).pack(fill="x")

        map_scroll = ScrollFrame(self.map_route_mode)
        map_scroll.pack(fill="both", expand=True, padx=8, pady=8)
        route = map_scroll.body
        ttk.Label(route, text="始点・経由点・終点を順番にクリックします。点どうしは直線でつながります。",
                  style="Panel.TLabel", wraplength=258, justify="left").pack(anchor="w", pady=(0, 7))
        route_buttons = ttk.Frame(route, style="Panel.TFrame")
        route_buttons.pack(fill="x", pady=(0, 7))
        ttk.Button(route_buttons, text="最後の点を戻す", command=lambda: self._edit_map_route(False)).pack(side="left")
        ttk.Button(route_buttons, text="全点をクリア", command=lambda: self._edit_map_route(True)).pack(side="left", padx=4)
        self.map_speed = MovementSpeed(route, self._update_gps_estimates)
        self.map_speed.pack(fill="x")
        self.map_estimate = tk.StringVar()
        ttk.Label(route, textvariable=self.map_estimate, style="Panel.TLabel", wraplength=258).pack(anchor="w", pady=(2, 7))
        self.map_play = ttk.Button(route, text="ルート移動を開始", style="Accent.TButton",
                                   command=lambda: self._start_gps("map"))
        self.map_play.pack(fill="x")

        gpx_scroll = ScrollFrame(self.gpx_mode)
        gpx_scroll.pack(fill="both", expand=True, padx=8, pady=8)
        gpx_view = gpx_scroll.body
        ttk.Label(gpx_view, text="GPXトラックのファイル", style="Panel.TLabel").pack(anchor="w")
        ttk.Entry(gpx_view, textvariable=self.gpx, state="readonly").pack(fill="x", pady=(3, 6))
        ttk.Button(gpx_view, text="ファイルを選んで地図に表示", command=self._pick_gpx).pack(fill="x", pady=(0, 6))
        self.gpx_preview = tk.StringVar()
        ttk.Label(gpx_view, textvariable=self.gpx_preview, style="Panel.TLabel", wraplength=258).pack(anchor="w")
        self.gpx_speed = MovementSpeed(gpx_view, self._update_gpx_speed, recorded=True)
        self.gpx_speed.pack(fill="x", pady=(4, 0))
        self.gpx_estimate = tk.StringVar()
        ttk.Label(gpx_view, textvariable=self.gpx_estimate, style="Panel.TLabel", wraplength=258).pack(anchor="w", pady=(2, 5))
        self.gpx_play = ttk.Button(gpx_view, text="端末でGPXを再生", style="Accent.TButton", state="disabled",
                                   command=lambda: self._start_gps("gpx"))
        self.gpx_play.pack(fill="x", pady=(0, 6))
        self.gpx_options = Disclosure(gpx_view, "記録時刻での再生設定")
        ttk.Checkbutton(self.gpx_options.body, text="記録時刻による待機を省略", variable=self.gpx_fast).pack(anchor="w")
        ttk.Label(self.gpx_options.body, text="待機のばらつき（ミリ秒）", style="Panel.TLabel").pack(anchor="w", pady=(5, 3))
        ttk.Entry(self.gpx_options.body, textvariable=self.gpx_jitter, width=12).pack(anchor="w")
        self.gpx_options.pack(fill="x")
        self.gps_modes.bind("<<NotebookTabChanged>>", lambda _event: self._refresh_gps_overlay(fit=True))
        map_scroll.bind_wheel()
        gpx_scroll.bind_wheel()
        self._update_gps_estimates()

        footer = ttk.Frame(page, style="Panel.TFrame")
        footer.pack(fill="x", pady=(8, 0))
        ttk.Button(footer, text="停止して通常の位置情報に戻す", command=self._stop_gps).pack(side="right")
        ttk.Label(footer, textvariable=self.location, style="Panel.TLabel", wraplength=680).pack(side="left")

    def _map_pick(self, latitude, longitude):
        mode = self.gps_modes.select()
        if mode == str(self.map_route_mode):
            point = (latitude, longitude)
            if not self.map_route_points or point != self.map_route_points[-1]:
                self.map_route_points.append(point)
                self._update_map_route()
            return
        if mode == str(self.gpx_mode):
            return
        self.latitude.set(f"{latitude:.6f}")
        self.longitude.set(f"{longitude:.6f}")
        self.location.set("地図の地点を選択しました。開始ボタンで端末に適用できます。")

    def _sync_marker(self):
        if self.gps_modes.select() != str(self.point_mode):
            return
        latitude, longitude = self.latitude.get(), self.longitude.get()
        try:
            check_coordinates(latitude, longitude)
        except InputError:
            self.gps_map.set_marker(None)
        else:
            self.gps_map.set_marker((float(latitude), float(longitude)))

    def _edit_map_route(self, clear):
        if clear:
            self.map_route_points.clear()
        elif self.map_route_points:
            self.map_route_points.pop()
        self._update_map_route()

    def _update_map_route(self):
        self.map_distance_m = route_distance(self.map_route_points)
        self._update_gps_estimates()
        self._refresh_gps_overlay()

    def _refresh_gps_overlay(self, *, fit=False):
        mode = self.gps_modes.select()
        if mode == str(self.map_route_mode):
            points = self.map_route_points
            self.gps_map.set_marker(points[-1] if points else None)
            self.gps_map.show_track([points], fit=fit and len(points) > 1)
        elif mode == str(self.gpx_mode):
            self.gps_map.set_marker(None)
            track = self.gpx_track
            segments = track.segments if track else []
            if len(segments) > 1 and self.gpx_speed.selected.get() != RECORDED_SPEED:
                segments = [list(chain.from_iterable(segments))]
            self.gps_map.show_track(segments, fit=fit)
        else:
            self.gps_map.show_track([], fit=False)
            self._sync_marker()

    def _update_gpx_speed(self):
        if self.gpx_speed.selected.get() == RECORDED_SPEED:
            self.gpx_options.pack(fill="x")
        else:
            self.gpx_options.pack_forget()
        self._update_gps_estimates()
        self._refresh_gps_overlay()

    def _update_gps_estimates(self):
        map_count = len(self.map_route_points)
        map_text = f"{map_count} 点　2か所以上を選んでください。"
        map_ready = False
        if self.map_distance_m >= 0.001:
            try:
                speed = self.map_speed.kmh()
                map_text = f"{map_count} 点　{self._route_estimate(self.map_distance_m, speed)}"
                map_ready = True
            except ValueError as error:
                map_text = str(error)
        self.map_estimate.set(map_text)
        self.map_play.state(["!disabled"] if map_ready else ["disabled"])

        track = self.gpx_track
        gpx_text = ""
        gpx_ready = False
        if track:
            try:
                speed = self.gpx_speed.kmh()
                distance = track.distance_m if speed is None else track.connected_distance_m
                gpx_ready = speed is None or distance >= 0.001
                gpx_text = self._route_estimate(distance, speed) if gpx_ready else "異なる地点が2か所以上必要です。"
            except ValueError as error:
                gpx_text = str(error)
        self.gpx_estimate.set(gpx_text)
        self.gpx_play.state(["!disabled"] if gpx_ready else ["disabled"])

    @staticmethod
    def _route_estimate(distance, speed):
        length = f"{distance:,.0f} m" if distance < 1000 else f"{distance / 1000:,.2f} km"
        if speed is None:
            return f"距離 {length}　記録時刻で再生"
        hours, remainder = divmod(ceil(distance / (speed / 3.6)), 3600)
        minutes, seconds = divmod(remainder, 60)
        duration = f"{hours}時間{minutes}分" if hours else f"{minutes}分{seconds}秒" if minutes else f"{seconds}秒"
        return f"距離 {length}　約{duration}"

    def _focus_gps(self):
        latitude, longitude = self.latitude.get(), self.longitude.get()
        try:
            check_coordinates(latitude, longitude)
        except InputError as error:
            self.location.set(str(error))
            return
        self.gps_map.focus_location(float(latitude), float(longitude))

    def _pick_gpx(self):
        file = filedialog.askopenfilename(parent=self, filetypes=[("GPXルート", "*.gpx")])
        if file:
            self.gpx.set(file)
            self.gpx_track = None
            self.gpx_preview.set("GPXトラックを読み込み中…")
            self._update_gps_estimates()
            self._refresh_gps_overlay()
            self.gps_map.load_track(file, self._gpx_preview_ready)

    def _gpx_preview_ready(self, track, error):
        self.gpx_track = track
        self.gpx_preview.set(error if error else f"{track.point_count:,} 点")
        self._update_gps_estimates()
        self._refresh_gps_overlay(fit=self.gps_modes.select() == str(self.gpx_mode))

    def _gps_target(self):
        if not self.installed or not self.selected_device():
            raise InputError("セットアップを完了し、画面上部でUSB端末を選択してください。")
        version = version_pair(self.device_version())
        if version is None:
            raise InputError("端末のOS版を読み取れません。ロックを解除して接続を更新してください。")
        return self.selected_device()[0], GPS if version >= (17, 0) else LEGACY_GPS

    def _start_gps(self, source):
        playback = None
        route = source != "point"
        try:
            udid, prefix = self._gps_target()
            if udid in self.gps_sessions:
                raise InputError("先にこの端末のシミュレーションを停止してください。")
            if source == "map":
                if self.map_distance_m < 0.001:
                    raise InputError("地図で異なる地点を2か所以上選んでください。")
                playback = {"points": list(self.map_route_points), "speed_kmh": self.map_speed.kmh()}
                label = self.map_speed.selected.get() + "でルート移動"
                parameters = ["play"]
            elif source == "gpx":
                gpx = Path(self.gpx.get()).expanduser()
                if self.gpx_track is None or gpx.suffix.lower() != ".gpx" or not gpx.is_file():
                    raise InputError("読み取れるGPXトラックを選んでください。")
                speed = self.gpx_speed.kmh()
                label = "GPXルート再生"
                if speed is None:
                    try:
                        jitter = int(self.gpx_jitter.get())
                    except ValueError:
                        raise InputError("待機のばらつきを0以上の整数で入力してください。") from None
                    if jitter < 0:
                        raise InputError("待機のばらつきを0以上にしてください。")
                    parameters = ["play", *(["--disable-sleep"] if self.gpx_fast.get() else []), "--", str(gpx), str(jitter)]
                else:
                    if self.gpx_track.connected_distance_m < 0.001:
                        raise InputError("GPXに異なる地点が2か所以上必要です。")
                    label = self.gpx_speed.selected.get() + "でGPX再生"
                    playback = {"filename": str(gpx), "speed_kmh": speed}
                    parameters = ["play"]
            else:
                latitude, longitude = self.latitude.get(), self.longitude.get()
                check_coordinates(latitude, longitude)
                parameters = ["set", "--", latitude, longitude]
                label = "固定位置を開始"
            self.location.set(f"{label}を実行中…" if route else "固定位置を適用中…")
            result = self._job(label, ["--no-color", *prefix.split(), *parameters], cli=True,
                               gps=(prefix == GPS), gps_route=playback, env=self._target_env(udid),
                               callback=lambda job: self._started_gps(udid, job))
        except (ValueError, OSError) as error:
            self.location.set(str(error))
            return
        self.gps_sessions[udid] = {"prefix": prefix, "result": result, "state": "starting", "route": route}

    def _started_gps(self, udid, result):
        session = self.gps_sessions.get(udid)
        if not session:
            return
        if session["state"] == "stopping":
            self._clear_gps(udid, session["prefix"])
        elif result.code == 0:
            session["state"] = "active"
            self.location.set("ルート再生が完了しました。停止ボタンで通常の位置に戻します。" if session["route"] else "固定位置を適用しました。")
        else:
            self.gps_sessions.pop(udid, None)
            self.location.set(f"位置情報の実行が終了しました（コード {result.code}）。必要に応じて停止ボタンで解除してください。")

    def _stop_gps(self):
        try:
            udid, prefix = self._gps_target()
        except InputError as error:
            self.location.set(str(error))
            return
        self._stop_gps_for(udid, prefix)

    def _stop_gps_for(self, udid, prefix):
        session = self.gps_sessions.get(udid)
        if session:
            if session["state"] == "stopping":
                return
            session["state"] = "stopping"
            result = session["result"]
            if result.code is None:
                self.location.set("実行を停止し、位置情報を解除しています…")
                self.runner.stop(result.job)
                return
        self._clear_gps(udid, prefix)

    def _clear_gps(self, udid, prefix):
        self.location.set("位置情報を解除しています…")
        result = self._job("通常の位置情報に戻す", ["--no-color", *prefix.split(), "clear"],
                           cli=True, env=self._target_env(udid),
                           callback=lambda job: self._cleared_gps(udid, job))
        self.gps_sessions[udid] = {"prefix": prefix, "result": result, "state": "stopping", "route": False}

    def _cleared_gps(self, udid, result):
        if result.code == 0:
            self.gps_sessions.pop(udid, None)
            self.location.set("シミュレーションを解除しました。通常の位置取得に戻ります。")
        else:
            self.gps_sessions[udid]["state"] = "failed"
            self.location.set(f"位置情報を解除できませんでした（コード {result.code}）。再接続して停止を再試行してください。")

    def _job(self, label, argv, *, collect=False, callback=None, present=True, **kwargs):
        job = self.runner.launch(label, argv, **kwargs)
        result = Result(job, stdout=[] if collect else None, callback=callback)
        ordinal = len(self.results) + 1
        key = f"{ordinal:03d}  {label}"
        self.results[key] = result
        self.jobs_list["values"] = list(self.results)
        if present:
            self._activate_result(result)
        elif self.active_result is None:
            self.working_result.set(key)
            self._switch_result()
        self._append(result, f"{label}\n")
        if kwargs.get("terminal"):
            self._append(result, "対話ウィンドウで入力と結果を確認できます。\n")
        if kwargs.get("secrets"):
            self._append(result, "機密入力を含むため、アプリ内ログは実行状態のみ表示します。\n")
        if file := kwargs.get("raw"):
            self._append(result, f"標準出力の保存先 {file}\n")
        return result

    def _activate_result(self, result):
        key = next((key for key, entry in self.results.items() if entry is result), None)
        if key:
            self._show_output()
            self.working_result.set(key)
            self._switch_result()

    def _switch_result(self, _event=None):
        self.active_result = self.results.get(self.working_result.get())
        self.output.config(state="normal")
        self.output.delete("1.0", "end")
        if self.active_result:
            self.output.insert("end", "".join(self.active_result.output))
            self.output.see("end")
        self.output.config(state="disabled")

    def _append(self, result, data):
        clean = CSI.sub("", data).replace("\r\n", "\n").replace("\r", "\n")
        if not clean:
            return
        result.output.append(clean)
        result.size += len(clean)
        removed = 0
        while result.size > 1_000_000 and result.output:
            length = len(result.output.popleft())
            result.size -= length
            removed += length
        if self.active_result is result:
            self.output.config(state="normal")
            self.output.insert("end", clean)
            if removed:
                self.output.delete("1.0", f"1.0+{removed}c")
            self.output.see("end")
            self.output.config(state="disabled")

    def _poll(self):
        import queue

        for _ in range(140):
            try:
                job, stage, data = self.runner.events.get_nowait()
            except queue.Empty:
                break
            result = next((item for item in self.results.values() if item.job is job), None)
            if result is None:
                continue
            if stage in ("stdout", "stderr"):
                if stage == "stdout" and result.stdout is not None:
                    result.stdout.append(data)
                if "IOS_PANEL_GPS_READY" in data:
                    for session in self.gps_sessions.values():
                        if session["result"] is result and session["state"] == "starting":
                            session["state"] = "active"
                        self.location.set("ルート再生が完了しました。到着地点を保持中です。" if session["route"] else
                                              "固定位置を適用しました。停止するまで保持します。")
                    data = data.replace("IOS_PANEL_GPS_READY", "")
                if not (stage == "stdout" and self.busy.get("catalog") is result):
                    self._append(result, data)
                if stage == "stderr" and "--remotepairing found no RemotePairing record;" in data:
                    self._append(result, "\nWi-Fi接続用の登録がありません。iPhone・iPadをUSBでつなぎ、"
                                 "画面操作の「Wi-Fi接続を登録（USB）」を開いて実行してください。\n")
                elif stage == "stderr" and "did not answer over RemotePairing (bonjour)" in data:
                    self._append(result, "\nWi-Fi接続用の登録はありますが、端末との接続を確立できませんでした。"
                                 "端末のロックを解除し、同じWi-Fiに接続した状態で"
                                 "画面操作の「Wi-Fi検出を確認」を実行してください。\n")
            elif stage == "error":
                self._append(result, "\n起動エラー　" + data + "\n")
            elif stage == "browser":
                self._append(result, f"画面操作をブラウザで開きます。 {data}\n")
                webbrowser.open(data)
            elif stage == "done":
                result.code = data
                state = "停止" if job.stopping.is_set() or data == 130 else ("完了" if data == 0 else "エラー")
                self._append(result, f"\n{state}（終了コード {data}）\n")
                if result.callback:
                    result.callback(result)
                result.stdout = None
        self.after(40, self._poll)

    def stop(self):
        result = self.active_result
        if not result or result.code is not None:
            return
        for udid, session in self.gps_sessions.items():
            if session["result"] is result and session["state"] != "stopping":
                self._stop_gps_for(udid, session["prefix"])
                return
        self.runner.stop(result.job)
        self._append(result, "停止を要求しました。\n")

    def send_input(self, eof=False):
        result = self.active_result
        if not result or result.code is not None or result.job.terminal:
            return
        self.runner.input(result.job, None if eof else self.response.get())
        self.response.delete(0, "end")

    def save_log(self):
        result = self.active_result
        if result is None:
            return
        filename = filedialog.asksaveasfilename(parent=self, defaultextension=".txt", filetypes=[("テキスト", "*.txt")])
        if filename:
            try:
                Path(filename).write_text("".join(result.output), encoding="utf-8")
            except OSError as error:
                self._dialog_error(str(error))

    def _dialog_error(self, message):
        messagebox.showerror("iOSパネル", message, parent=self)

    def elevate(self):
        if os.name == "nt":
            import ctypes
            source = ROOT / "bootstrap.ps1"
            shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
            params = f'-NoLogo -NoProfile -STA -ExecutionPolicy Bypass -WindowStyle Hidden -File "{source}"'
            status = ctypes.windll.shell32.ShellExecuteW(None, "runas", str(shell), params, str(ROOT), 0)
            if status <= 32 and status != 5:
                self._dialog_error(f"管理者権限での起動に失敗しました（コード {status}）。")

    def _close(self):
        gps = [(udid, data) for udid, data in self.gps_sessions.items() if data["state"] != "failed"]
        if gps:
            for udid, data in gps:
                self._stop_gps_for(udid, data["prefix"])
            messagebox.showinfo("位置情報を解除中", "位置情報の解除結果を確認してから、もう一度ウィンドウを閉じてください。", parent=self)
            return
        running = [result for result in self.results.values() if result.code is None]
        if running or self.gps_sessions:
            hint = "実行中の操作を止めて終了しますか？" if not self.gps_sessions else "位置情報の解除に失敗した端末があります。このまま終了しますか？"
            if not messagebox.askyesno("iOSパネルを閉じる", hint, parent=self, default="no"):
                return
            for result in running:
                self.runner.stop(result.job)
            if running:
                self.after(200, self._finish_close)
                return
        self.destroy()

    def _finish_close(self):
        if any(result.code is None for result in self.results.values()):
            self.after(200, self._finish_close)
        else:
            self.destroy()


def decode_json(buffer):
    clean = CSI.sub("", buffer).strip()
    return json.loads(clean)


def main():
    Panel().mainloop()


def launch():
    try:
        main()
    except Exception:
        import ctypes
        import traceback

        filename = ROOT / "startup-error.txt"
        try:
            filename.write_text(traceback.format_exc(), encoding="utf-8")
        except OSError:
            pass
        ctypes.windll.user32.MessageBoxW(None, f"iOSパネルの起動に失敗しました。\n{filename}", "iOSパネル", 0x10)


if __name__ == "__main__":
    main()
