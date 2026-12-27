# SPDX-License-Identifier: GPL-3.0-or-later
"""Dedicated screens for Windows and browser utilities."""

from contextlib import suppress
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import filedialog, ttk
import webbrowser

from .config import PYTHON
from .forms import ScrollFrame
from .operations import MIRROR
from .tool_actions import OPERATIONS, command_args
from .tool_catalog import TOOLS, find_program, load_paths, resolve_tool, save_path


class UtilityView(ttk.Frame):
    def __init__(self, parent, panel):
        super().__init__(parent, style="Panel.TFrame", padding=14)
        self.panel = panel
        self.paths = load_paths()
        self.running = {}
        self.key = None
        self.sources = {key: tk.StringVar() for key in OPERATIONS}
        self.companions = {key: tk.StringVar() for key, action in OPERATIONS.items() if action.companion_filter}
        self.fields = {key: {name: tk.StringVar(value=initial) for name, _, initial in action.fields}
                       for key, action in OPERATIONS.items()}
        self.last_actions = {}
        self.strip = tk.BooleanVar()

        toolbar = ttk.Frame(self, style="Panel.TFrame")
        toolbar.pack(fill="x", pady=(0, 9))
        ttk.Label(toolbar, text="便利ツール", style="PageTitle.TLabel").pack(side="left")
        self.query = tk.StringVar()
        ttk.Label(toolbar, text="検索", style="Panel.TLabel").pack(side="left", padx=(20, 6))
        ttk.Entry(toolbar, textvariable=self.query, width=29).pack(side="left", fill="x", expand=True)
        groups = ["すべて", *dict.fromkeys(tool.category for tool in TOOLS.values())]
        self.category = ttk.Combobox(toolbar, state="readonly", values=groups, width=14)
        self.category.set(groups[0])
        self.category.pack(side="left", padx=(8, 0))
        ttk.Button(toolbar, text="シャッター音・消音モード", command=self._open_shutter_controls).pack(side="right", padx=(8, 0))
        self.category.bind("<<ComboboxSelected>>", lambda _event: self._fill_list())
        self.query.trace_add("write", lambda *_: self._fill_list())

        paned = ttk.Panedwindow(self, orient="horizontal")
        paned.pack(fill="both", expand=True)
        sidebar = ttk.Frame(paned)
        paned.add(sidebar, weight=0)
        self.menu = ttk.Treeview(sidebar, show="tree", selectmode="browse")
        self.menu.column("#0", width=262, minwidth=180, stretch=False)
        scrollbar = ttk.Scrollbar(sidebar, command=self.menu.yview)
        self.menu.config(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.menu.pack(fill="both", expand=True)
        self.menu.bind("<<TreeviewSelect>>", self._selection)
        self.scroll = ScrollFrame(paned)
        paned.add(self.scroll, weight=1)
        self._fill_list()
        self.select("localsend")

    @staticmethod
    def _open_shutter_guide():
        webbrowser.open("https://support.apple.com/ja-jp/guide/iphone/iph6cfaf98b6/ios")

    def _open_shutter_controls(self):
        self._clear_screen()
        body = self.scroll.body
        ttk.Label(body, text="シャッター音・消音モード", style="PageTitle.TLabel").pack(anchor="w", padx=12, pady=(10, 6))
        ttk.Label(body, style="Panel.TLabel", wraplength=620, justify="left", text=(
            "画面操作を起動して、ブラウザ左側の「消音モードを開く」を押します。"
            "iPhoneの画面にコントロールセンターが表示されたら、ベルのアイコンで消音を切り替えます。\n\n"
            "消音モードは着信や通知にも適用されます。一部の国や地域では標準カメラのシャッター音が鳴ります。"
        )).pack(anchor="w", fill="x", padx=12, pady=(0, 10))
        ttk.Button(body, text="ブラウザで画面操作へ", style="Accent.TButton",
                   command=lambda: self.panel.open_operation(tuple(MIRROR.split()))).pack(anchor="w", padx=12)
        ttk.Button(body, text="Appleの手順を開く", command=self._open_shutter_guide).pack(anchor="w", padx=12, pady=(6, 0))
        self.scroll.bind_wheel()

    def _fill_list(self):
        self.menu.delete(*self.menu.get_children())
        terms = self.query.get().casefold().split()
        category = self.category.get()
        for key, tool in TOOLS.items():
            if category not in ("すべて", tool.category):
                continue
            operations = " ".join(f"{action.name} {action.description} {action.suffix}"
                                  for action in (OPERATIONS[name] for name in tool.actions))
            labels = f"{tool.name} {tool.category} {tool.description} {operations}".casefold()
            if any(term not in labels for term in terms):
                continue
            group = "group:" + tool.category
            if not self.menu.exists(group):
                self.menu.insert("", "end", iid=group, text=tool.category, open=True)
            self.menu.insert(group, "end", iid=key, text=tool.name)
        if self.key and self.menu.exists(self.key):
            self.menu.selection_set(self.key)
        else:
            first = next((self.menu.get_children(group)[0] for group in self.menu.get_children()), None)
            if first:
                self.menu.selection_set(first)
            else:
                self.key = None
                self._clear_screen()
                ttk.Label(self.scroll.body, text="検索に一致するツールがありません。", style="Panel.TLabel").pack(
                    anchor="w", padx=12, pady=10)

    def select(self, key):
        if not self.menu.exists(key):
            self.category.set("すべて")
            self.query.set("")
            self._fill_list()
        self.menu.selection_set(key)
        self.menu.see(key)
        self._render(key)

    def _selection(self, _event):
        selected = self.menu.selection()
        if selected and selected[0] in TOOLS and selected[0] != self.key:
            self._render(selected[0])

    def _clear_screen(self):
        for child in self.scroll.body.winfo_children():
            child.destroy()

    def _render(self, key):
        self.key = key
        self._clear_screen()
        tool = TOOLS[key]
        body = ttk.Frame(self.scroll.body, style="Panel.TFrame", padding=(16, 7, 14, 10))
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=tool.name, style="PageTitle.TLabel").pack(anchor="w")
        ttk.Label(body, text=tool.description, style="Panel.TLabel", wraplength=600, justify="left").pack(
            fill="x", pady=(5, 7))
        if tool.guide:
            help_box = ttk.LabelFrame(body, text="使い方", padding=(10, 6))
            help_box.pack(fill="x", pady=(0, 9))
            ttk.Label(help_box, text=tool.guide, wraplength=565, justify="left").pack(fill="x")
        links = ttk.Frame(body, style="Panel.TFrame")
        links.pack(fill="x", pady=(0, 8))
        if not tool.binaries and tool.actions:
            ttk.Button(links, text="Appleのバックアップ案内",
                       command=lambda: webbrowser.open(tool.website)).pack(side="left")
        elif not tool.binaries:
            ttk.Button(links, text="ブラウザで開く", style="Accent.TButton",
                       command=lambda: webbrowser.open(tool.website)).pack(side="left", padx=(0, 5))
        else:
            ttk.Button(links, text="Windows版の配布ページ", command=lambda: webbrowser.open(tool.website)).pack(
                side="left", padx=(0, 5))
        if tool.repo:
            ttk.Button(links, text="GitHubで見る", command=lambda: webbrowser.open(tool.github)).pack(side="left")
        if tool.binaries:
            self._setup_controls(body, key)
        if tool.actions:
            self._action_picker(body, key, tool.actions)
        self.scroll.canvas.yview_moveto(0)
        self.scroll.bind_wheel()

    def _setup_controls(self, parent, key):
        tool = TOOLS[key]
        executable = resolve_tool(key, self.paths)
        frame = ttk.LabelFrame(parent, text="Windows版", padding=9)
        frame.pack(fill="x")
        status = self.running.get(key)
        if not status:
            status = f"利用可能　{executable}" if executable else "Windows版の準備が必要です。"
        ttk.Label(frame, text=status, wraplength=555, justify="left").pack(anchor="w", pady=(0, 5))
        main = ttk.Frame(frame)
        main.pack(fill="x")
        if not tool.actions:
            launch = "AltServerを管理者として起動" if key == "altstore" else f"{tool.name}を起動"
            ttk.Button(main, text=launch, style="Accent.TButton",
                       command=lambda: self._launch(key), state="normal" if executable else "disabled").pack(
                side="left", padx=(0, 5))
        if not executable and (tool.winget or tool.asset):
            label = f"GitHubから取得（{tool.asset.version}）" if tool.asset else "WinGetでインストール"
            ttk.Button(main, text=label, style="Accent.TButton",
                       command=lambda: self._prepare(key), state="disabled" if key in self.running else "normal").pack(
                side="left", padx=(0, 5))
        ttk.Button(main, text="実行ファイルを選ぶ", command=lambda: self._choose_executable(key)).pack(side="left")
        ttk.Button(main, text="再確認", command=lambda: self._render(key)).pack(side="left", padx=(5, 0))

    def _choose_executable(self, key):
        filename = filedialog.askopenfilename(parent=self, title=f"{TOOLS[key].name}の実行ファイル",
                                              filetypes=[("Windows実行ファイル", "*.exe")])
        if not filename:
            return
        path = Path(filename)
        expected = {name.casefold() for name in TOOLS[key].binaries}
        if TOOLS[key].actions and path.name.casefold() not in expected:
            names = "、".join(TOOLS[key].binaries)
            self.panel._dialog_error(f"{names} を選んでください。")
            return
        try:
            save_path(key, path)
        except OSError as error:
            self.panel._dialog_error(f"実行ファイルの場所を保存できません。{error}")
            return
        self.paths[key] = path
        self._render(key)

    def _launch(self, key):
        executable = resolve_tool(key, self.paths)
        if not executable:
            self.panel._dialog_error("Windows版の実行ファイルを選んでください。")
            return
        try:
            os.startfile(str(executable), "runas" if key == "altstore" else "open", cwd=str(executable.parent))
        except OSError as error:
            self.panel._dialog_error(f"{TOOLS[key].name}を起動できませんでした。{error}")

    def _prepare(self, key):
        if key in self.running:
            return
        tool = TOOLS[key]
        terminal = False
        if tool.asset:
            args = [str(PYTHON), "-m", "ios_panel.tool_download", key]
            status = "GitHubの配布ファイルを取得中…"
        else:
            winget = find_program("winget.exe")
            if not winget:
                self.panel._dialog_error("WinGetが見つかりません。Windows版の配布ページから準備できます。")
                return
            args = [str(winget), "install", "--id", tool.winget, "--exact", "--source", "winget"]
            terminal = True
            status = "WinGetを実行中… 表示されたウィンドウの案内に従ってください。"
        self.running[key] = status
        self._render(key)

        def done(result):
            self.running.pop(key, None)
            if result.code == 0 and not resolve_tool(key, self.paths):
                self.panel._append(result, "\n実行ファイルを検出できない場合は、ファイルの場所を手動で選べます。\n")
            if self.key == key:
                self._render(key)

        self.panel._job(tool.name + " の準備", args, terminal=terminal, callback=done)

    def _action_picker(self, parent, key, actions):
        frame = ttk.LabelFrame(parent, text="機能", padding=10)
        frame.pack(fill="x", pady=(9, 0))
        options = {OPERATIONS[action].name: action for action in actions}
        selector = ttk.Combobox(frame, state="readonly", values=list(options))
        selector.set(OPERATIONS[self.last_actions.get(key, actions[0])].name)
        selector.pack(fill="x", pady=(0, 7))
        body = ttk.Frame(frame, style="Panel.TFrame")
        body.pack(fill="x")

        def selected(_event=None):
            action = options[selector.get()]
            self.last_actions[key] = action
            for child in body.winfo_children():
                child.destroy()
            self._action_fields(body, key, action)
            self.scroll.bind_wheel(body)

        selector.bind("<<ComboboxSelected>>", selected)
        selected()

    def _action_fields(self, parent, key, action):
        operation = OPERATIONS[action]
        ttk.Label(parent, text=operation.description, style="Panel.TLabel", wraplength=525, justify="left").pack(
            anchor="w", pady=(0, 7))
        source = self.sources[action]
        if operation.source_filter or operation.folder:
            self._file_field(parent, source, operation.source_filter, folder=operation.folder)
        companion = self.companions.get(action)
        if companion is not None:
            self._file_field(parent, companion, operation.companion_filter)
        fields = self.fields[action]
        if operation.fields:
            row = ttk.Frame(parent, style="Panel.TFrame")
            row.pack(fill="x", pady=(0, 8))
            for name, label, _ in operation.fields:
                ttk.Label(row, text=label, style="Panel.TLabel").pack(side="left")
                ttk.Entry(row, textvariable=fields[name], width=10).pack(side="left", padx=(4, 9))
        if key == "imagemagick":
            ttk.Checkbutton(parent, text="位置情報などのメタデータを出力に含めない", variable=self.strip).pack(
                anchor="w", pady=(0, 5))
        label = "変換して保存" if operation.suffix else "確認する"
        ttk.Button(parent, text=label, style="Accent.TButton",
                   command=lambda: self._run(key, action, source.get(), self.strip.get(),
                                             companion=companion.get() if companion else "",
                                             values={name: item.get() for name, item in fields.items()})).pack(anchor="w")

    def _file_field(self, parent, variable, file_filter, *, folder=False):
        row = ttk.Frame(parent, style="Panel.TFrame")
        row.pack(fill="x", pady=(0, 8))
        ttk.Entry(row, textvariable=variable, state="readonly", width=25).pack(side="left", fill="x", expand=True)
        label = "フォルダを選ぶ" if folder else f"{file_filter[0]}を選ぶ"
        ttk.Button(row, text=label, command=lambda: self._pick(file_filter, variable, folder)).pack(side="left", padx=(6, 0))
        if folder:
            ttk.Button(row, text="標準", command=lambda: variable.set("")).pack(side="left", padx=(4, 0))

    def _pick(self, file_filter, variable, folder):
        if folder:
            filename = filedialog.askdirectory(parent=self, mustexist=True)
        else:
            filename = filedialog.askopenfilename(parent=self, filetypes=[file_filter, ("すべてのファイル", "*.*")])
        if filename:
            variable.set(filename)

    def _run(self, key, action, filename, strip, *, companion="", values=None):
        operation = OPERATIONS[action]
        source = Path(filename).absolute() if filename else None
        if operation.source_filter and (source is None or not source.is_file()):
            self.panel._dialog_error("先に読み込むファイルを選んでください。")
            return
        if operation.folder and source is not None and not source.is_dir():
            self.panel._dialog_error("指定されたフォルダが見つかりません。")
            return
        if not TOOLS[key].binaries:
            params = [str(source)] if source else []
            self.panel._job(operation.name, [str(PYTHON), "-m", "ios_panel.iphone_files", action, *params])
            return
        executable = resolve_tool(key, self.paths)
        if not executable:
            self.panel._dialog_error(f"{TOOLS[key].name}のWindows版を準備するか、実行ファイルを選んでください。")
            return
        if secondary := {"media_info": "ffprobe.exe", "usb_summary": "ideviceinfo.exe"}.get(action):
            direct = executable.resolve().with_name(secondary)
            executable = direct if direct.is_file() else find_program(secondary)
            if not executable:
                self.panel._dialog_error(f"{secondary} が見つかりません。同じツールが入ったフォルダを指定してください。")
                return
        windows_pause = executable.name.lower() == "exiftool(-k).exe"
        if action == "live_pair":
            other = Path(companion).absolute() if companion else None
            if other is None or not other.is_file():
                self.panel._dialog_error("照合するLive PhotosのMOVも選んでください。")
                return
            if windows_pause:
                self.panel._dialog_error("照合には、結果を取り込める exiftool.exe を登録してください。")
                return
            args = command_args(action, executable, source=source, companion=other)
            self.panel._job(operation.name, args, collect=True, callback=self._live_pair_result)
            return
        device = self.panel.selected_device() if key in ("libimobiledevice", "go_ios") else None
        try:
            args = command_args(action, executable, source=source, strip=strip,
                                udid=device[0] if device else None, **(values or {}))
        except ValueError as error:
            self.panel._dialog_error(str(error))
            return
        if not operation.suffix:
            self.panel._job(operation.name, args, terminal=windows_pause)
        else:
            self._convert(operation, source, args)

    def _live_pair_result(self, result):
        if result.code != 0:
            return
        try:
            photo, video = json.loads("".join(result.stdout))
            still_id = photo.get("Apple:ContentIdentifier")
            video_id = video.get("Keys:ContentIdentifier")
        except (ValueError, AttributeError, TypeError):
            self.panel._append(result, "\n照合結果を読み取れませんでした。\n")
            return
        if not isinstance(still_id, str) or not isinstance(video_id, str) or not still_id.strip() or not video_id.strip():
            status = "両方のファイルの識別子を確認できませんでした。"
        elif still_id.strip().casefold() == video_id.strip().casefold():
            status = "識別子が一致しました。同じLive Photoの写真と動画です。"
        else:
            status = "識別子が異なります。別の写真または動画です。"
        self.panel._append(result, "\n" + status + "\n")

    def _convert(self, operation, source, args):
        filename = filedialog.asksaveasfilename(parent=self, initialdir=str(source.parent),
                                                initialfile=source.stem + "_変換" + operation.suffix,
                                                defaultextension=operation.suffix, confirmoverwrite=False,
                                                filetypes=[(operation.suffix[1:].upper(), "*" + operation.suffix)])
        if not filename:
            return
        destination = Path(filename)
        if destination.suffix.lower() != operation.suffix or destination.exists():
            self.panel._dialog_error(f"別の新しいファイル名を選んでください。拡張子は {operation.suffix} です。")
            return
        try:
            temporary = TemporaryDirectory(prefix="ios-panel-convert-", dir=destination.parent,
                                           ignore_cleanup_errors=True)
        except OSError as error:
            self.panel._dialog_error(f"保存先を準備できません。{error}")
            return
        converted = Path(temporary.name) / ("converted" + operation.suffix)

        def done(result):
            try:
                if result.code == 0 and not result.job.stopping.is_set():
                    if not converted.is_file() or converted.stat().st_size == 0:
                        raise OSError("有効な出力ファイルが作られませんでした。")
                    if destination.exists():
                        raise FileExistsError("保存先に同じ名前のファイルがあります。")
                    converted.rename(destination)
                    self.panel._append(result, f"\n保存先　{destination}\n")
            except OSError as error:
                self.panel._append(result, f"\n出力を保存できませんでした。{error}\n")
            finally:
                with suppress(OSError):
                    temporary.cleanup()

        self.panel._job(operation.name, [*args, str(converted)], callback=done)
