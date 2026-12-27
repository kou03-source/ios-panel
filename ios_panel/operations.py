# SPDX-License-Identifier: GPL-3.0-or-later
"""Japanese labels, common tasks, and release-specific compatibility hints."""

CATEGORIES = {
    "activation": "アクティベーション", "afc": "端末ファイル", "amfi": "開発者モード・アプリ署名",
    "apps": "アプリ管理", "backup2": "バックアップ・復元", "bonjour": "ネットワーク探索",
    "btlogger": "Bluetooth ログ", "companion": "ペアリング済み周辺機器", "crash": "クラッシュレポート",
    "cryptex": "Cryptex イメージ", "developer": "開発者ツール", "diagnostics": "端末診断・バッテリー",
    "doctor": "接続環境診断", "idam": "デバイス間オーディオ・MIDI", "lockdown": "端末設定・ペアリング",
    "mobilesync": "連絡先・カレンダー同期", "mounter": "開発者イメージ", "notification": "システム通知",
    "pcap": "ネットワークキャプチャ", "power-assertion": "スリープ抑止", "processes": "プロセス一覧",
    "profile": "構成プロファイル", "provision": "プロビジョニングプロファイル", "remote": "リモート接続",
    "restore": "OS 更新・復元・リカバリ", "springboard": "ホーム画面", "syslog": "システムログ",
    "usbmux": "USB・Wi-Fi 接続", "version": "インストール版確認", "webinspector": "Safari・WebView 検査",
}
WORDS = {
    "list": "一覧", "ls": "一覧", "info": "情報", "state": "状態", "status": "状態",
    "set": "設定", "get": "取得", "clear": "解除・消去", "remove": "削除", "rm": "削除",
    "delete": "削除", "install": "インストール", "uninstall": "アンインストール", "launch": "起動",
    "watch": "監視", "monitor": "監視", "live": "ライブ", "collect": "収集", "capture": "キャプチャ",
    "pull": "PCにコピー", "push": "端末に転送", "fetch": "取得", "download": "ダウンロード",
    "device": "端末", "process": "プロセス", "processes": "プロセス", "battery": "バッテリー",
    "single": "現在値", "display": "画面", "screenshot": "スクリーンショット",
    "serve-web": "ブラウザで画面操作", "serve-vnc": "VNCで画面操作", "screen": "画面",
    "location": "位置情報", "simulate-location": "位置情報シミュレーション", "play": "ルート再生",
    "pair": "ペアリング", "unpair": "ペアリング解除", "mode": "モード", "shell": "対話シェル",
    "developer": "開発者", "enable": "有効化", "disable": "無効化", "restart": "再起動",
    "shutdown": "電源を切る", "sleep": "スリープ", "forward": "ポート転送", "tunneld": "トンネル常駐",
    "tunnel": "トンネル", "backup": "バックアップ作成", "restore": "復元", "erase": "消去",
    "encryption": "暗号化", "password": "パスワード", "update": "OS更新", "date": "日時",
    "language": "言語", "locale": "地域", "icon": "アイコン", "wallpaper": "壁紙", "orientation": "画面の向き",
    "query": "照会", "parse": "解析", "start": "開始", "stop": "停止", "copy": "コピー",
    "directory": "フォルダ", "file": "ファイル", "read": "読み取り", "write": "書き込み",
    "create": "作成", "rename": "名前変更", "app": "アプリ", "apps": "アプリ", "kill": "終了",
    "signal": "シグナル", "button": "ボタン", "tap": "タップ", "swipe": "スワイプ", "type": "文字入力",
    "clipboard": "クリップボード", "notifications": "通知", "network": "ネットワーク", "audio": "音声",
    "video": "映像", "stream": "ストリーム", "debugserver": "デバッグサーバー", "lsym": "シンボル",
    "proclist": "プロセス一覧", "applist": "アプリ一覧", "sysmon": "システム監視", "oslog": "OSログ",
    "condition": "動作条件", "recovery": "リカバリモード", "mount": "マウント", "auto": "自動",
    "keys": "キー", "name": "名前", "out": "出力先", "output": "出力先", "bundle_id": "アプリのID",
    "package": "パッケージ", "local_file": "PC上のパス", "remote_file": "端末内のパス",
    "backup_directory": "バックアップフォルダ", "latitude": "緯度", "longitude": "経度",
    "filename": "ファイル", "timing_randomness_range": "待機時間のばらつき（ミリ秒）",
    "udid": "端末ID", "ecid": "端末ECID", "verbose": "詳細ログの回数",
    "verbosity": "詳細ログの回数", "color": "色付き出力", "help": "ヘルプ", "reconnect": "自動再接続",
}

MIRROR = "developer core-device display serve-web"
WIFI_PAIR = "lockdown remotepairing"
WIFI_DISCOVERY = "bonjour remotepairing"
SCREENSHOT = "developer dvt screenshot"
GPS = "developer dvt simulate-location"
LEGACY_GPS = "developer simulate-location"

QUICK = {
    "端末": [
        ("端末情報", "lockdown info"), ("バッテリー情報", "diagnostics battery single"),
        ("信頼・ペアリング", "lockdown pair"), ("接続環境を診断", "doctor"),
        ("開発者モードを確認", "amfi developer-mode-status"), ("開発者モードを有効化", "amfi enable-developer-mode"),
        ("開発者イメージを自動マウント", "mounter auto-mount"), ("トンネルを起動", "remote tunneld"),
    ],
    "画面": [("ブラウザで画面操作", MIRROR), ("スクリーンショットを保存", SCREENSHOT),
             ("別方式でスクリーンショット", "developer core-device screen-capture screenshot")],
    "アプリ": [("アプリ一覧", "apps list"), ("IPAをインストール", "apps install"),
              ("アプリをアンインストール", "apps uninstall")],
    "ファイル": [("iPhone・iPadからPCへコピー", "afc pull"), ("PCからiPhone・iPadへコピー", "afc push"),
                 ("端末内ファイル一覧", "afc ls"), ("アプリ書類をPCへコピー", "apps pull"),
                 ("PCからアプリ書類へコピー", "apps push")],
    "バックアップ": [("バックアップ作成", "backup2 backup"), ("バックアップ復元", "backup2 restore"),
                     ("バックアップ情報", "backup2 info")],
    "ログ": [("システムログを表示", "syslog live"), ("システムログを収集", "syslog collect"),
            ("クラッシュレポートを一覧表示", "crash ls"), ("クラッシュレポートを保存", "crash pull")],
}

LABELS = {cmd: label for buttons in QUICK.values() for label, cmd in buttons}
WORDS.update({
    "activate": "端末をアクティベート", "deactivate": "アクティベーションを解除", "afc": "アプリ書類の対話操作",
    "allocations": "メモリ割り当てを記録", "assistive-touch": "AssistiveTouchを設定",
    "auxiliary-metadata": "補助サービス情報を表示", "available-scenarios": "利用できる位置シナリオ",
    "browse": "利用できる端末を探す", "capabilities": "対応機能を表示", "cdp": "CDPデバッグ接続を開始",
    "check-in": "サービスにチェックイン", "cloud": "iCloudバックアップを設定",
    "cloud-configuration": "クラウド構成を表示・設定", "configuration-inquiry": "IDAMの構成を確認",
    "drag": "画面をドラッグ", "multi-drag": "複数の指でドラッグ", "dump": "内容を書き出す",
    "dyld-metrics": "動的ローダーの計測値", "element-attributes": "画面要素の属性を表示",
    "energy": "消費電力", "enter": "リカバリモードに入る", "exit": "リカバリモードを終了",
    "enter-dfu": "DFUモードに入る", "events": "イベント", "extract": "ファイルを取り出す",
    "flush": "クラッシュレポートを転送対象にする", "fps": "フレームレートを計測",
    "graphics": "画面描画を計測", "har": "Web通信をHARに記録", "heartbeat": "ハートビート接続を確認",
    "ioregistry": "ハードウェア情報を表示", "is-running-pid": "PIDでプロセスの動作を確認",
    "itunes": "iTunes互換のアクティベーション情報", "key": "キー入力を送る",
    "lldb": "LLDBデバッグを開始", "lookup": "開発者イメージを確認", "memgraph": "メモリグラフを取得",
    "memlimitoff": "プロセスのメモリ制限を解除", "mg": "端末の構成情報を照会",
    "mobdev2": "Wi-Fi接続の端末を探す", "netstat": "ネットワーク接続一覧", "nonce": "署名用ノンスを取得",
    "observe": "通知を受信", "observe-all": "すべての通知を受信", "opened-tabs": "開いているタブを表示",
    "paste": "端末のクリップボードを読む", "personalization-identifiers": "個別化に使う端末識別子を表示",
    "pgrep": "名前でプロセスを探す", "pkill": "名前でプロセスを終了", "post": "通知を送信",
    "preflight": "OS復元に必要な端末情報を確認", "preflight-requests": "復元の事前リクエストを確認",
    "press": "端末のボタンを押す", "ps": "動作中のプロセスを表示", "ramdisk": "復元用RAMディスクを起動",
    "remotepairing": "ネットワーク経由のペアリング", "remotepairing-manual-pairing": "手動ペアリング可能な端末を探す",
    "request-unlock-token": "管理用のロック解除トークンを取得", "reset": "設定をリセット",
    "roll": "更新", "cryptex": "Cryptex", "personalization": "個別化", "rotate": "端末画面を回転",
    "rsd": "RSDサービスを探す", "run-audit": "アクセシビリティ検査を実行", "save": "保存",
    "send-report": "HID入力レポートを送信", "service": "サービスを開く", "session": "操作セッションを開始",
    "show": "表示", "stackshot": "プロセスのスタック情報を取得", "stat": "ファイルの属性を表示",
    "store": "保存", "supervise": "端末を監視対象に設定", "supported-audit-types": "実行できる検査を表示",
    "sysdiagnose": "システムの診断ログを保存", "system": "システム全体", "threshold": "しきい値",
    "trace-codes": "トレースコードを表示", "tss": "Appleの署名データを取得",
    "umount-personalized": "個別化した開発者イメージを取り外す", "unback": "バックアップを展開",
    "unlock": "デバイスのロック画面を解除", "user-interface-style": "ライト・ダーク表示を設定",
    "version": "バージョン", "vm-regions": "仮想メモリ領域を表示", "webdav": "PCからWebDAVでファイルに接続",
    "wifi": "Wi-Fi", "wifi-connections": "端末へのWi-Fi接続を設定",
    "window-size": "画面の大きさを表示", "xcuitest": "XCUITestを実行",
})
LABELS.update({
    "usbmux list": "接続端末を一覧表示", "version": "ライブラリのバージョンを確認",
    "developer dvt simulate-location set": "緯度・経度を指定して移動（iOS 17以降）",
    "developer dvt simulate-location play": "GPXの経路を再生（iOS 17以降）",
    "developer dvt simulate-location clear": "通常の位置情報に戻す（iOS 17以降）",
    "developer simulate-location set": "緯度・経度を指定して移動（iOS 16以前）",
    "developer simulate-location play": "GPXの経路を再生（iOS 16以前）",
    "developer simulate-location clear": "通常の位置情報に戻す（iOS 16以前）",
})

GUIDES = {
    "lockdown info": "端末の機種、OSバージョン、端末名などを表示します。",
    "diagnostics battery single": "バッテリー残量や充電状態を表示します。",
    "lockdown pair": "USBで接続してiPhone・iPadのロックを解除します。端末の画面で「信頼」を押してください。",
    WIFI_PAIR: "画面操作をWi-Fiで使うための登録です。iPhone・iPadをUSBで接続し、画面のロックを解除してください。「このコンピュータを信頼」が出たら「信頼」を押します。",
    WIFI_DISCOVERY: "画面操作用のBonjour応答を探します。USBを外し、PCと端末を同じWi-Fiに接続して、端末のロックを解除したまま実行してください。結果が [] のときは応答が届いていません。",
    "doctor": "このPCが端末を認識できるか、USBドライバーや接続状態を確認します。",
    "amfi developer-mode-status": "画面操作や位置情報に必要な開発者モードの状態を確認します。",
    "amfi enable-developer-mode": "端末に開発者モードの有効化を要求します。端末側に再起動や確認が表示されたら操作してください。",
    "mounter auto-mount": "対象端末に合う開発者イメージを取得して読み込みます。画面操作などの準備に使います。",
    "remote tunneld": "Windowsから旧バージョンのiOSの開発者サービスに接続する際に、必要に応じて起動します。",
    MIRROR: "iPhone・iPadの画面をブラウザで開きます。クリックでタップ、ドラッグでスワイプ、キーボードで入力できます。Windowsでは、映像の乱れを避けるためPC側で映像を処理する互換モードで開きます。",
    SCREENSHOT: "端末の画面を撮影し、このPCで選んだ場所にPNGとして保存します。",
    "developer core-device screen-capture screenshot": "Core Deviceを使って端末の画面を撮影し、PNGを保存します。",
    "apps list": "端末に入っているアプリを一覧表示します。アプリのIDも確認できます。",
    "apps install": "このPCにあるIPAファイルを選択します。端末に対応し、有効な署名が付いたIPAを使ってください。",
    "apps uninstall": "削除するアプリのID（例 com.example.app）を入力します。IDは「アプリ一覧」で確認できます。",
    "afc pull": "コピー元の端末内パスと、保存先のPC上の場所を指定します。「端末内ファイル一覧」でコピー元を探せます。",
    "afc push": "コピー元のPCファイルと、送り先の端末内パスを指定します。端末のメディア領域に転送します。",
    "afc ls": "端末内のフォルダに入っているファイルを表示します。最上位を表示するには「/」を使います。",
    "apps pull": "ファイル共有に対応するアプリのID、端末内パス、PC上の保存先を指定します。",
    "apps push": "ファイル共有に対応するアプリのID、PCファイル、端末内の保存先を指定します。",
    "backup2 backup": "端末のバックアップを保存するフォルダをこのPCから選びます。",
    "backup2 restore": "復元するバックアップのフォルダを選びます。暗号化されている場合は詳細設定でパスワードを入力します。",
    "backup2 info": "このPCにあるバックアップのフォルダを選ぶと、バックアップの情報を表示します。",
    "syslog live": "端末のシステムログをリアルタイムで表示します。結果欄の「停止」で終わります。",
    "syslog collect": "端末のシステムログをまとめて保存します。保存先を選んでから開始します。",
    "crash ls": "アプリやシステムのクラッシュレポートを一覧表示します。",
    "crash pull": "クラッシュレポートをこのPCに保存します。出力先を選んでから開始します。",
    "usbmux list": "このPCからアクセスできるiPhone・iPadの一覧を表示します。",
}

FIELD_GUIDES = {
    (WIFI_PAIR, "pair"): "チェックを入れて実行すると、このPCにWi-Fi接続用の登録を作成します。",
    (MIRROR, "remotepairing"): "Wi-Fiで画面操作する場合に選びます。最初に「Wi-Fi接続を登録（USB）」を実行し、PCと端末を同じWi-Fiに接続してください。",
    ("apps uninstall", "bundle_id"): "削除するアプリのID。例 com.example.app",
    ("apps install", "package"): "端末にインストールするIPAファイルを選択します。",
    ("afc pull", "remote_file"): "端末側にあるコピー元。例 /DCIM",
    ("afc pull", "local_file"): "PC側に作るコピーのパスを指定します。",
    ("afc push", "local_file"): "PCにあるコピー元のファイルまたはフォルダです。",
    ("afc push", "remote_file"): "端末側のコピー先。例 /Downloads/ファイル名",
    ("afc ls", "remote_file"): "一覧表示する端末内のフォルダ。最上位は / です。",
    ("backup2 backup", "backup_directory"): "バックアップを保存するPCのフォルダです。",
    ("backup2 restore", "backup_directory"): "復元元のバックアップが入ったPCのフォルダです。",
    ("backup2 restore", "password"): "暗号化バックアップの作成時に使ったパスワードです。",
}

RELATED = {
    "apps uninstall": ("apps list",), "apps install": ("apps list",),
    "afc pull": ("afc ls",), "afc push": ("afc ls",),
    "backup2 restore": ("backup2 info",), MIRROR: ("mounter auto-mount", "amfi developer-mode-status"),
    SCREENSHOT: ("mounter auto-mount",), "remote tunneld": ("doctor",),
}


def japanese(name):
    return WORDS.get(name, " ".join(WORDS.get(part, part) for part in name.split("-")))


def title(path):
    if not path:
        return "共通オプション"
    category = CATEGORIES.get(path[0], path[0])
    if len(path) == 1:
        return category
    return LABELS.get(" ".join(path), category + " › " + " › ".join(japanese(item) for item in path[1:]))


def action_name(path):
    return title(path).split(" › ")[-1]


def guide(path):
    command = " ".join(path)
    if command.startswith((GPS + " ", LEGACY_GPS + " ")):
        return {
            "set": "指定した緯度・経度を端末に適用します。「地図で選ぶ」から地点をクリックすることもできます。",
            "play": "GPXに記録されたトラックを端末で再生します。「地図で選ぶ」から経路を確認できます。",
            "clear": "端末の位置情報シミュレーションを解除します。",
        }.get(path[-1], "")
    return GUIDES.get(command, "")


def run_label(path):
    command = " ".join(path)
    return {
        "lockdown info": "端末情報を表示", "diagnostics battery single": "バッテリー情報を表示",
        "lockdown pair": "端末をペアリング", "doctor": "診断を開始", "apps list": "アプリ一覧を表示",
        "apps install": "インストールする", "apps uninstall": "アンインストールする",
        "afc pull": "PCにコピーする", "afc push": "端末にコピーする", "afc ls": "一覧を表示",
        "backup2 backup": "バックアップを開始", "backup2 restore": "復元する", "backup2 info": "情報を表示",
        "syslog live": "ログの表示を開始", "crash pull": "レポートを保存",
        MIRROR: "画面をブラウザで開く", SCREENSHOT: "スクリーンショットを保存",
        WIFI_DISCOVERY: "Wi-Fi検出を開始",
        "developer core-device screen-capture screenshot": "スクリーンショットを保存",
    }.get(command, action_name(path) if path else "共通オプションで実行")


def version_pair(value):
    try:
        major, dot, tail = str(value).partition(".")
        minor = tail.partition(".")[0] if dot else "0"
        return int(major), int(minor)
    except ValueError:
        return None


def compatibility(path, version):
    text = "実機で未確認"
    if not path:
        return "このPC上で処理します。"
    name = " ".join(path)
    v = version_pair(version)
    if name.startswith("developer"):
        text += "。開発者モードが必要な場合があります。Core Device または旧OSの開発者サービスでは開発者イメージも用意してください。"
        if v and (17, 0) <= v < (17, 4):
            text += " このOSのWindows接続には管理者権限の tunneld と対応ドライバーが必要です。"
    if name.startswith("developer core-device") and v and v < (17, 0):
        return "この端末は非対応。Core Deviceには iOS・iPadOS 17 以降が必要です。"
    if (name.startswith("developer core-device display ") and path[-1] in
            ("serve-web", "serve-vnc", "start-video-stream", "start-audio-stream")
            or name in ("developer core-device watch", "remote pair-host")):
        if v and v < (27, 0):
            return "この端末は非対応。iOS・iPadOS 27 以降が必要です。"
        text += " iOS・iPadOS 27 以降。"
        if path[-1] == "serve-vnc":
            text += " WindowsのVNC映像デコードにはPyAVを使用します。"
    if name.startswith(LEGACY_GPS) and v and v >= (17, 0):
        return "この端末は非対応。位置情報画面からiOS 17以降用のDVTを使用してください。"
    if name == "developer debugserver lldb" and v and v < (17, 0):
        return "この端末は非対応。この操作には iOS・iPadOS 17 以降が必要です。"
    if name.startswith("developer wda"):
        text += " 端末に署名済みのWebDriverAgentが必要です。"
    if name.startswith("developer debugserver"):
        text += " LLDB連携には外部ツールと対応するトンネルが必要な場合があります。"
    if name == "remote tunneld":
        text += " カーネルトンネルには管理者権限と対応ドライバーが必要です。"
    if path[0] == "restore":
        text += " 操作によりAppleのドライバー、署名中のIPSW、リカバリまたはDFUモードが必要です。"
    return text


def option_note(path, param):
    opts = param["opts"]
    if any(flag in opts for flag in ("--native", "--exclusive-usb", "--vdm", "--daemonize")):
        return "このオプションを有効にする設定はWindows非対応です。"
    if path == tuple("developer core-device display serve-vnc".split()) and "--decoder" in opts:
        return "Windowsは auto または av。vt はmacOS専用です。"
    if path == tuple("developer core-device display serve-vnc".split()) and "--audio" in opts:
        return "ホスト側の音声再生にはmacOSが必要です。"
    return ""


def needs_confirmation(path):
    return bool(path and (
        path[0] == "restore" and path[-1] in ("update", "ramdisk", "restart", "enter", "enter-dfu", "exit")
        or path[-1] in ("erase-device", "restore", "uninstall", "rm", "remove", "delete", "clear-passcode",
                        "clear-restrictions-password", "unpair", "delete-pair", "remove-file", "remove-directory",
                        "change-password", "supervise", "enable-developer-mode", "restart", "shutdown", "deactivate")
        or path in (("crash", "clear"), ("provision", "clear"))
    ))


def interactive(path):
    return bool(path and (
        path[-1] in ("shell", "afc", "service", "developer-service", "js-shell", "lldb", "enter-dfu")
        or path in (("remote", "pair"), ("remote", "pair-host"), ("restore", "update"),
                    ("restore", "tss"), ("restore", "ramdisk"), ("lockdown", "pair-wireless"))
    ))
