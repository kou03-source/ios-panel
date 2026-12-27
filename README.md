# iOS Panel

A Windows desktop GUI for working with **your own** iPhone and iPad, built on top of [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) **11.65.0**.

iOS Panel reads the installed command line tool at start-up and turns all **303 commands** into a Japanese-language window with guided forms, a map, a screen mirror and a set of helper tools for photos, videos and backups.

> The interface is in Japanese. The source code and this README are in English.

**License:** [GPL-3.0-or-later](LICENSE)

---

## Highlights

- **Every CLI command is exposed** — the app inspects the installed `pymobiledevice3` CLI (Typer) and generates an input form for each of the 303 commands, including every option, argument, multiple value and flag. Nothing is hard-coded, so the GUI is checked against the official CLI reference at start-up and reports any difference.
- **Guided operation screens** — each feature has a dedicated screen with the required inputs first, optional settings under *詳細設定* (advanced settings), and logs / reconnection under *共通オプション* (common options).
- **Screen mirroring** — shows iOS / iPadOS devices in the browser and lets you click, drag and type. Needs developer mode and a developer disk image.
- **Files** — transfers over AFC (media area), plus app documents for apps that share them.
- **Location simulation** — click the map to drop a pin, type latitude / longitude directly, drag to pan, wheel or `+` / `−` to zoom, and replay GPX tracks with a route preview.
- **Route playback** — pick start / via / destination points on the map and replay the path at walking (4.5 km/h), jogging (8 km/h), running (12 km/h), cycling (18 km/h), car (45 km/h) or any custom speed (0.1–300 km/h), with distance and duration estimates.
- **Built-in inspector** — reads iPhone backups, `.ipa`, `.ipsw`, configuration profiles and `plist` files without unpacking them.
- **Helper tools** — one-click preparation (with size and SHA-256 verification) for FFmpeg, ImageMagick, ExifTool, HandBrakeCLI, MediaInfo, iLEAPP, AltServer and more.

---

## Requirements

| | |
| --- | --- |
| OS | Windows 11, 64-bit — **x64 (Intel / AMD)** or **ARM64** |
| Device | iPhone / iPad with a USB data cable, unlocked and trusted |
| Driver | Apple Mobile Device driver (installed with iTunes or the Apple Devices app) |
| Python | 3.11 – 3.14, x64 build. The launcher downloads Python 3.13.16 for you if needed |
| Network | Internet access for the first setup, and for optional tool downloads |

---

## Quick start

1. Clone or download this repository.
2. Double-click **`Start-iOS-Panel.cmd`**.
3. If no usable Python is found, a window asks you to set one up — press **Pythonをセットアップ**. The launcher downloads the official Python 3.13.16 installer from python.org, verifies its SHA-256, installs it into `.runtime\` inside this folder and creates an app-private `.venv\`.
4. In the app, open the **セットアップ** (Setup) tab and press **セットアップ**. This installs `pymobiledevice3==11.65.0` and its dependencies from `requirements.txt` into `.venv\`.
5. Connect the device with a USB data cable, unlock it and tap **信頼** (Trust) on *"Trust this computer?"*.
6. Press **接続を更新** (Refresh connection) and pick your device at the top. The home screen then opens device info, battery, diagnostics and more.

> A folder path that contains Japanese characters or spaces works fine.

---

## Intel, AMD and ARM64

The launcher works the same way on every 64-bit Windows PC:

- **Intel / AMD (x64)** — uses an existing x64 Python if one is installed, otherwise downloads the official x64 installer.
- **Windows on ARM (ARM64)** — the launcher deliberately uses the **x64 build** of Python as well. It runs under Windows' built-in x64 emulation, and every dependency installs from a prebuilt wheel, so **no C compiler is required**. Two pymobiledevice3 dependencies (`lzfse` and `pylzss`, pulled in by `pyimg4`) publish `win_amd64` wheels but no `win_arm64` wheels; a native ARM64 Python would try to compile them from source and fail on a PC without Visual Studio Build Tools. A native ARM64 Python that is already installed is detected and skipped for this reason.
- **Optional tools** — where the upstream project publishes a native ARM64 build, the app downloads that one (`iLEAPP`, `HandBrakeCLI`). Tools that are x64 only (`go-ios`, `iPAGet`, `OrchardBridge`, `AppleFileViewer`) run under x64 emulation on ARM64.
- A broken or stale `.venv` (for example one created by a different Python) is detected and rebuilt from scratch.

---

## Optional helper tools

Open them from the home screen or **便利ツール** (Helper tools). Search by name or purpose; every screen links to the upstream page.

| Tool | What it does |
| --- | --- |
| LocalSend | Send photos, videos and files between iPhone and Windows on the same network |
| KDE Connect | Pair iPhone and PC on the same network and share files |
| PairDrop | Transfer files from the browser on iPhone and PC |
| ImageMagick | Convert HEIC to JPEG / PNG, optionally stripping metadata |
| FFmpeg | Convert MOV to MP4, cut clips, grab still frames, extract audio, inspect media |
| ExifTool | Show capture metadata and match Live Photo stills with their MOV |
| HandBrakeCLI | Convert iPhone videos to 1080p / 720p MP4 (x64 and ARM64 builds) |
| MediaInfo | Show HDR format, codecs, colour space |
| RawTherapee | Open and adjust DNG raw photos copied from iPhone |
| OrchardBridge | Browse photos and videos on a USB-connected iPhone and copy what you want |
| AppleFileViewer | Browse photos, contacts and more in an iPhone backup stored on the PC |
| iLEAPP | Build a report of settings and logs from your own backup (x64 and ARM64 builds) |
| AltStore Classic / AltServer | Run installable IPAs (including your own builds) on your iPhone |
| iPAGet | Look up App Store app info and inspect IPAs |
| libimobiledevice | List USB devices and read basic device info |
| go-ios | Check USB connection, device info, battery and storage |
| iPhone File Inspector | Built in: find Windows backups and inspect IPA / IPSW / profiles / plist |
| gpx.studio | Draw and edit GPX routes in the browser; open it from the location screen |

Tools that need a Windows build can be installed from the app via WinGet or GitHub, or you can point the app at an executable you already have. GitHub downloads are checked against the published size and SHA-256 before anything is unpacked.

---

## Command coverage and verification

| Checked | Result |
| --- | --- |
| Versioned official CLI reference | 303 runnable commands, 30 top-level groups |
| Registration code in the PyPI 11.65.0 commit | 303 runnable commands, 0 differences from the reference |
| GUI before setup (Windows) | Virtual environment creation from the launcher verified in a folder with Japanese characters and spaces; 303 individual screens, search and back navigation verified |
| Run-time forms after setup | Generated from the installed Typer; the Setup tab reconciles official reference, CLI self-count and GUI count |
| Behaviour on Windows | Required / choice / repeated / multiple values, common and group options, Japanese and spaced paths, stdin / stdout, binary output, secret-log suppression and stopping long jobs verified |
| Location map | Simple map, point picking, coordinate entry, dragging, zoom and GPX preview verified; road tiles verified with a test image and the cache (external tile access was not verified in the build environment) |
| Installed CLI | 303 commands read from pymobiledevice3 11.65.0 and Typer; matches the official reference. **Operation against a physical USB device has not been verified** |
| Fresh setup on Windows on ARM | x64 Python 3.13.16 installed into `.runtime\`, `.venv\` created, all dependencies installed from wheels without a compiler, 303 commands loaded with 0 differences |

Windows cannot use macOS-only options such as `--native`, `--vdm` or `--exclusive-usb`. VNC video is decoded with PyAV on Windows; `VideoToolbox` is macOS only. Developer features on iOS 17.0–17.3 need an administrator tunnel and a matching driver on Windows. These conditions are shown on the matching operation screens.

References:

- [pymobiledevice3 11.65.0 on PyPI](https://pypi.org/project/pymobiledevice3/11.65.0/)
- [Official CLI reference (11.65)](https://doronz88.github.io/pymobiledevice3/11.65/cli/)
- [pymobiledevice3 installation guide](https://doronz88.github.io/pymobiledevice3/latest/installation/)
- [Python 3.13.16 release page](https://www.python.org/downloads/release/python-31316/)
- [Screen mirroring](https://doronz88.github.io/pymobiledevice3/latest/guides/screen-mirroring/)
- [Tunnels on iOS 17+ and Windows requirements](https://doronz88.github.io/pymobiledevice3/latest/guides/ios17-tunnels/)
- [GPS / GPX command definitions in the pinned release](https://github.com/doronz88/pymobiledevice3/blob/9d54c30ed2a37c761ec43dbdb9eeaaa613daecb2/pymobiledevice3/cli/developer/dvt/simulate_location.py)
- [OpenStreetMap copyright](https://www.openstreetmap.org/copyright) · [Natural Earth terms of use](https://www.naturalearthdata.com/about/terms-of-use/)

The road map fetches tiles for the visible area from OpenStreetMap. When tiles are unavailable, the bundled Natural Earth data is drawn instead. Picking a point on the map never moves the device by itself.

---

## Project layout

```
Start-iOS-Panel.cmd     Launcher (runs bootstrap.ps1 with Windows PowerShell)
bootstrap.ps1           Finds or installs Python, creates .venv, starts the app
requirements.txt        pymobiledevice3==11.65.0
ios_panel/
  app.py, forms.py      GUI and generated input forms
  catalog.py            Reads the CLI structure at run time
  official_commands.json Reference used for auditing and the pre-setup list
  inputs.py             Value validation
  runner.py, worker.py  CLI execution, I/O and stopping jobs
  map_view.py           Map, coordinate conversion, GPX route preview
  gps_route.py          Speed, route distance and speed-based GPX generation
  operations.py         Feature catalogue and descriptions
  mirror_video.py/.js   Browser screen mirroring
  iphone_files.py       Built-in backup / IPA / IPSW / profile / plist inspector
  tool_catalog.py       Optional tool registry (incl. ARM64 assets)
  tool_download.py      Verified download and extraction of pinned releases
  tool_actions.py       Argument lists for the file / device operations
  utility_view.py       Helper tools screen
  map_land.json         Bundled low-resolution land data
```

Generated folders (`.venv/`, `.runtime/`, `.tools/`, `.map-cache/`) are ignored by git.

---

## Notes and limitations

- iOS Panel only talks to devices you own and have unlocked and trusted. It does not bypass passcodes or activation locks.
- Some commands (erase, restore, uninstall, clear passcode) are destructive; the app marks them clearly before running.
- Location simulation, developer disk images and screen mirroring require a supported iOS version and, on iOS 17+, an administrator tunnel.
- Shutter sound cannot be silenced in some countries and regions; the app links to Apple's explanation.

---

## License

iOS Panel is free software: you can redistribute it and/or modify it under the terms of the **GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version** (GPL-3.0-or-later).

It is distributed in the hope that it will be useful, but **without any warranty**; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the [LICENSE](LICENSE) file for the full text.

This project drives and links against [pymobiledevice3](https://github.com/doronz88/pymobiledevice3), which is also licensed under GPL-3.0-or-later.

---

# 日本語

Windows 11 で、自分の iPhone・iPad を操作する日本語 GUI です。使用するライブラリは **pymobiledevice3 11.65.0** です。

## はじめかた

1. このリポジトリを取得します。
2. エクスプローラーで **Start-iOS-Panel.cmd** をダブルクリックします。
3. 使える Python がない場合は「Pythonをセットアップ」が表示されるので、そのボタンを押します。python.org の公式インストーラーを取得し、SHA-256 を照合してから、このフォルダの `.runtime` に導入し、アプリ専用の `.venv` を作ります。
4. アプリの「セットアップ」タブで「セットアップ」を押します。`requirements.txt` のパッケージが `.venv` に入ります（初回はインターネット接続を使用します）。
5. Apple の USB 接続用ドライバーを用意し、USB データケーブルで端末を接続します。ロックを解除し、「このコンピュータを信頼しますか？」で「信頼」を押します。
6. 「接続を更新」を押し、上部の一覧から端末を選びます。

日本語や空白を含むフォルダでも動作します。

## Intel / ARM への対応

- **Intel / AMD (x64)**：既存の x64 Python があればそれを使い、なければ公式の x64 インストーラーを取得します。
- **Windows on ARM (ARM64)**：このアプリは ARM64 でも **x64 版の Python** を使います。Windows の x64 エミュレーション上で動作し、依存パッケージはすべてビルド済みホイールで入るため、**C コンパイラは不要**です。pymobiledevice3 の依存にある `lzfse` と `pylzss`（`pyimg4` 経由）は `win_arm64` 向けホイールを配布していないため、ARM64 ネイティブの Python ではソースからのビルドが必要になり、Visual Studio Build Tools のない PC では失敗します。そのため、インストール済みの ARM64 Python は検出しても使いません。
- **便利ツール**：ARM64 版が公開されているものは ARM64 版を取得します（iLEAPP、HandBrakeCLI）。x64 のみのもの（go-ios、iPAGet、OrchardBridge、AppleFileViewer）はエミュレーションで動作します。
- 別の Python で作られた壊れた `.venv` は検出して作り直します。

## 操作

- **機能一覧**では、日本語名、CLI 名、オプション名で検索できます。カテゴリで絞り込み、「機能を開く」で専用画面に移ります。
- **各機能の画面**では、必要な入力と実行ボタンを先に表示します。任意のオプションは「詳細設定」、ログや再接続は「共通オプション」から開けます。複数値は「＋ 値を追加」で入力します。
- **画面**では、対象端末をブラウザで表示し、クリック、ドラッグ、文字入力で操作できます。開発者モードと開発者イメージが必要です。
- **ファイル**の通常の転送範囲は AFC のメディア領域です。アプリ書類は共有に対応するアプリで操作できます。
- **位置情報**では、地図上のクリックでピンを置き、緯度・経度を直接入力できます。ドラッグで移動、ホイールか「＋」「−」で拡大・縮小できます。「GPXを再生」では、準拠したトラックファイルを選ぶと、再生前に経路を地図で確認できます。
- **ルート移動**では、地図で出発点・経由点・到着点を順に選び、ウォーキング（4.5 km/h）、ジョギング（8 km/h）、ランニング（12 km/h）、自転車（18 km/h）、車（45 km/h）、任意の速度（0.1〜300 km/h）で再生できます。
- **位置情報の停止**は「停止して通常の位置情報に戻す」を押します。
- **実行結果**は上部の「実行結果」から開きます。「停止」は選択中の処理に適用します。バイナリを保存するときは「CLI名・ヘルプ」で「標準出力をファイルに直接保存」を選べます。
- **対話ウィンドウ**は「CLI名・ヘルプ」から選べます。機密入力付きの実行は、アプリのログに終了状態だけを残します。

道路地図は表示範囲のタイルを OpenStreetMap から取得します。取得できない場合は、同梱の Natural Earth データを使った簡易地図を表示します。画面で地点を選んだだけでは端末の位置は変わりません。

## 便利ツール

ホームか上部の「便利ツール」から開けます。ツール名や用途で検索でき、各画面に配布元へのリンクがあります。

| ツール | できること |
| --- | --- |
| LocalSend | iPhone と Windows の両方でアプリを開き、同じネットワークで写真・動画・ファイルを送受信する |
| KDE Connect | 同じネットワークの iPhone と PC をペアリングして、ファイルなどを共有する |
| PairDrop | iPhone と PC のブラウザを開いてファイルを送受信する |
| ImageMagick | HEIC を JPEG・PNG に変換する。出力から撮影情報などを省く設定も選べる |
| FFmpeg | MOV を MP4 に変換、指定区間の切り出し、指定時刻の静止画保存、音声抽出、動画情報の表示を行う |
| ExifTool | 写真の撮影情報を表示し、Live Photos の静止画と MOV の識別子を照合する |
| HandBrakeCLI | iPhone の動画を 1080p・720p 向けの MP4 に変換する（x64 / ARM64 版） |
| MediaInfo | 動画の HDR 方式、コーデック、色空間などを表示する |
| RawTherapee | iPhone からコピーした DNG 形式の RAW 写真を開いて調整する |
| OrchardBridge | USB で接続した iPhone の写真や動画を見ながら、保存したい項目を PC にコピーする |
| AppleFileViewer | PC 上にある iPhone バックアップから、写真や連絡先などを確認する |
| iLEAPP | 管理している iPhone バックアップから、設定やログのレポートを作る（x64 / ARM64 版） |
| AltStore Classic / AltServer | 自作などのインストール可能な IPA を自分の iPhone で使う |
| iPAGet | App Store のアプリ情報や、扱える IPA の内容を確認する |
| libimobiledevice | USB で認識された端末を一覧表示し、端末情報を読み取る |
| go-ios | USB の認識、端末情報、バッテリー状態、ストレージを確認する |
| iPhoneファイル検査 | Windows 上のバックアップを見つけ、IPA・IPSW・構成プロファイル・plist の情報を読み取る（アプリ内蔵） |
| gpx.studio | ブラウザの地図上で GPX を作成・編集する |

Windows 版が必要なツールは、画面から WinGet か GitHub で準備するか、インストール済みの実行ファイルを選びます。GitHub 取得ボタンがあるものは、公開されたサイズと SHA-256 を照合してから準備します。

## 確認状況

| 照合対象 | 確認結果 |
| --- | --- |
| 版付き公式 CLI リファレンス | 実行コマンド 303 件、最上位の分類 30 件 |
| PyPI 11.65.0 の公開コミットにある登録コード | 実行コマンド 303 件、リファレンスと差分 0 件 |
| セットアップ前の Windows GUI | 日本語と空白を含むフォルダで、起動ファイルからの仮想環境作成を確認。303 件の個別画面、検索、戻る操作を確認 |
| セットアップ後の実行用フォーム | インストール済み Typer から生成し「セットアップ」タブで件数を照合 |
| Windows 上の動作テスト | フォームの必須値・選択値・繰り返し・複数要素、共通・グループオプション、日本語と空白を含むパス、標準入出力、バイナリ保存、機密ログ抑止、長時間処理の停止を確認 |
| 位置情報の地図 | 簡易地図、地点クリック、座標入力、ドラッグ、拡大・縮小、GPX の経路表示を確認 |
| インストール済み CLI | 303 件を読み込み、公式リファレンスと一致。USB 実機の操作は未確認 |
| ARM64 での新規セットアップ | x64 Python 3.13.16 を `.runtime` に導入し、`.venv` 作成、コンパイラなしで全依存をインストール、303 件を差分 0 で読み込み |

Windows では、macOS 専用の `--native`、`--vdm`、`--exclusive-usb` などは使えません。VNC 映像を Windows で処理する場合は PyAV を使用し、VideoToolbox 指定は macOS 専用です。iOS 17.0〜17.3 の開発者機能は Windows で管理者権限のトンネルと対応ドライバーを必要とします。

## 注意

- 自分が所有し、ロックを解除して信頼した端末だけを操作します。パスコードやアクティベーションロックを回避する機能はありません。
- 消去・復元・アンインストール・パスコード消去などは取り消せない操作です。実行前に画面で明示します。
- シャッター音は一部の国や地域では消音できません。

## ライセンス

iOS Panel はフリーソフトウェアです。**GNU 一般公衆利用許諾書（GPL）第 3 版、またはそれ以降の版**（GPL-3.0-or-later）の条件の下で、再配布および改変ができます。

本ソフトウェアは有用であることを願って配布されますが、**いかなる保証もありません**。商品性や特定目的への適合性についての黙示的な保証すら含みません。全文は [LICENSE](LICENSE) を参照してください。

このプロジェクトは、同じく GPL-3.0-or-later の [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) を利用し、一部を直接読み込んでいます。
