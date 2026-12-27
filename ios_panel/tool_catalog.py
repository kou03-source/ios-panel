# SPDX-License-Identifier: GPL-3.0-or-later
"""Windows integrations for public iOS-related projects."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import platform
import shutil
from tempfile import NamedTemporaryFile

from .config import ROOT

TOOL_FILES = ROOT / ".tools"
TOOL_SETTINGS = ROOT / ".tool-paths.json"


@dataclass(frozen=True)
class Asset:
    version: str
    filename: str
    size: int
    sha256: str


@dataclass(frozen=True)
class Tool:
    name: str
    category: str
    description: str
    repo: str
    website: str
    binaries: tuple[str, ...] = ()
    winget: str = ""
    installed_paths: tuple[str, ...] = ()
    actions: tuple[str, ...] = ()
    asset: Asset | None = None
    asset_arm64: Asset | None = None
    guide: str = ""

    @property
    def github(self):
        return "https://github.com/" + self.repo


TOOLS = {
    "localsend": Tool(
        "LocalSend", "送受信", "iPhone・iPadとPCの間で、写真・動画・ファイルを同じネットワーク上で送受信します。",
        "localsend/localsend", "https://localsend.org/download",
        ("localsend_app.exe",), "LocalSend.LocalSend",
        (r"%ProgramFiles%\LocalSend\localsend_app.exe", r"%LOCALAPPDATA%\Programs\LocalSend\localsend_app.exe"),
        guide="PCとiPhoneの両方でLocalSendを開き、送信側でファイルと受信する端末を選びます。",
    ),
    "pairdrop": Tool(
        "PairDrop", "送受信", "iPhoneとPCのブラウザを使って、写真やファイルを送受信します。",
        "schlagmichdoch/PairDrop", "https://pairdrop.net/",
        guide="iPhoneとPCでPairDropを開き、表示された相手を選びます。",
    ),
    "kdeconnect": Tool(
        "KDE Connect", "送受信", "同じネットワークのiPhoneとWindowsをペアリングして、ファイルなどを共有します。",
        "KDE/kdeconnect-ios", "https://kdeconnect.kde.org/download.html",
        ("kdeconnect-app.exe", "kdeconnect-indicator.exe"), "KDE.KDEConnect",
        (r"%ProgramFiles%\KDE Connect\bin\kdeconnect-app.exe",
         r"%LOCALAPPDATA%\Programs\KDE Connect\bin\kdeconnect-app.exe"),
        guide="iPhone用アプリも入れ、PCのKDE Connectでペアリングします。使える機能は端末のOSによって異なります。",
    ),
    "imagemagick": Tool(
        "ImageMagick", "写真・動画", "iPhoneのHEIC写真を一般的な画像形式に変換します。",
        "ImageMagick/ImageMagick", "https://imagemagick.org/download/#windows",
        ("magick.exe",), "ImageMagick.Q16-HDRI",
        (r"%ProgramFiles%\ImageMagick-*\magick.exe", r"%LOCALAPPDATA%\Programs\ImageMagick-*\magick.exe"),
        ("heic_jpg", "heic_png"),
        guide="HEICを読めるWindows版を準備し、JPEGかPNGを選んで写真と保存先を指定します。位置情報などのメタデータを省く設定もあります。",
    ),
    "ffmpeg": Tool(
        "FFmpeg", "写真・動画", "iPhoneのMOVなどをMP4に変換し、音声の取り出しや動画情報の確認もできます。",
        "FFmpeg/FFmpeg", "https://www.gyan.dev/ffmpeg/builds/",
        ("ffmpeg.exe",), "Gyan.FFmpeg",
        (r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg_*\*\bin\ffmpeg.exe",
         r"%ProgramFiles%\WinGet\Packages\Gyan.FFmpeg_*\*\bin\ffmpeg.exe"),
        ("mov_mp4", "video_clip", "video_frame", "video_audio", "media_info"),
        guide="PC上のファイルを選んで、変換、トリミング、静止画保存などを使えます。HDR動画はMP4変換後に色味が変わる場合があります。",
    ),
    "exiftool": Tool(
        "ExifTool", "写真・動画", "写真や動画から撮影日時、機種、解像度などを読み取ります。",
        "exiftool/exiftool", "https://exiftool.org/",
        ("exiftool.exe", "exiftool(-k).exe"), "OliverBetz.ExifTool",
        (r"%ProgramFiles%\ExifTool\exiftool.exe", r"%LOCALAPPDATA%\Programs\ExifTool\exiftool.exe"),
        ("image_info", "live_pair"),
        guide="ファイルを選ぶと撮影情報を表示します。Live Photos照合では静止画とMOVを選び、exiftool.exeを登録してください。",
    ),
    "handbrake": Tool(
        "HandBrakeCLI", "写真・動画", "iPhoneからコピーした動画を、720pまたは1080p向けのMP4に変換します。",
        "HandBrake/HandBrake", "https://handbrake.fr/downloads2.php",
        ("HandBrakeCLI.exe",), actions=("handbrake_1080", "handbrake_720"),
        asset=Asset("1.12.0", "HandBrakeCLI-1.12.0-win-x86_64.zip", 27263814,
                    "1b2e6b7dbd78e434d681a5171f779358ea0b4b73392fc182804c146bd37af4b7"),
        asset_arm64=Asset("1.12.0", "HandBrakeCLI-1.12.0-win-aarch64.zip", 20443202,
                          "9984145a51a5b6d3454764addbd8b519f75b4430d3e37a89e4c73cafd2f58838"),
        guide="Windows CLI版を準備し、画質に合わせて1080pか720pを選びます。1080pは細部を残したい場合、720pは容量を抑えたい場合に使えます。",
    ),
    "mediainfo": Tool(
        "MediaInfo", "写真・動画", "iPhoneの動画のHDR方式、コーデック、解像度、色の情報を確認します。",
        "MediaArea/MediaInfo", "https://mediaarea.net/en/MediaInfo/Download/Windows",
        ("MediaInfo.exe",), "MediaArea.MediaInfo",
        (r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\MediaArea.MediaInfo_*\*\MediaInfo.exe",
         r"%ProgramFiles%\WinGet\Packages\MediaArea.MediaInfo_*\*\MediaInfo.exe"),
        ("mediainfo_hdr",), guide="WindowsのCLI版を準備し、MOVやMP4などを選ぶと、詳細を実行結果に表示します。",
    ),
    "rawtherapee": Tool(
        "RawTherapee", "写真・動画", "DNG形式のRAW写真を開き、露出や色を調整するWindowsアプリです。",
        "RawTherapee/RawTherapee", "https://github.com/RawTherapee/RawTherapee/releases/latest",
        ("rawtherapee.exe",), "RawTherapee.RawTherapee",
        (r"%ProgramFiles%\RawTherapee\*\rawtherapee.exe", r"%ProgramFiles%\RawTherapee*\rawtherapee.exe"),
        guide="Windows版を起動し、iPhoneからコピーしたDNGを開きます。RAWの対応はカメラやデータの形式によって異なります。",
    ),
    "orchardbridge": Tool(
        "OrchardBridge", "バックアップ", "USB接続したiPhoneの写真と動画を確認し、必要な項目をWindowsのフォルダにバックアップします。",
        "dogs1231992/OrchardBridge", "https://github.com/dogs1231992/OrchardBridge/releases/latest",
        ("OrchardBridge_v2_2026_09_19.exe", "OrchardBridge.exe"),
        asset=Asset("v2.2026.09.19", "OrchardBridge_v2_2026_09_19.exe", 89516173,
                    "a1b15f5422c5f48e146c327503bebd1ad6616f21f86b8e8c67e5f14ce4368e39"),
        guide="iPhoneのロックを解除し、USBで接続してPCを信頼します。保存先やコピーする写真はOrchardBridgeで選べます。",
    ),
    "applefileviewer": Tool(
        "AppleFileViewer", "バックアップ", "PCに保存したiPhoneバックアップを開き、写真、連絡先、メッセージなどを確認します。",
        "gokhanozgezer/applefileviewer", "https://github.com/gokhanozgezer/applefileviewer/releases/latest",
        ("AppleFileViewer-Windows-Portable.exe", "AppleFileViewer.exe", "Apple File Viewer.exe"),
        asset=Asset("v1.0.0", "AppleFileViewer-Windows-Portable.exe", 122627624,
                    "a75738fdb37eb0059b24410ef8af974c2f5d8025259c05034d3635c0dd09e3fe"),
        guide="Appleデバイスアプリ、iTunes、Finderなどで作った自分のバックアップを選びます。暗号化した場合は、作成時のパスワードをAppleFileViewerで入力します。",
    ),
    "ileapp": Tool(
        "iLEAPP", "バックアップ", "iPhoneバックアップなどから、iOSログや設定・アプリデータのレポートを作成します。",
        "abrignoni/iLEAPP", "https://github.com/abrignoni/iLEAPP/releases/latest",
        ("ileapp.exe", "iLEAPP.exe", "ileappGUI.exe"),
        asset=Asset("v2026.5.1", "iLEAPP-2026.5.1-windows-x64-portable.zip", 71684042,
                    "e2209490a827c80783b9b0c8be2fe4c1ce2c6dac01d28ab6b3cbd87422a87915"),
        asset_arm64=Asset("v2026.5.1", "iLEAPP-2026.5.1-windows-arm64-portable.zip", 62706486,
                          "4cb39029f3b5e5d81a5926f1922054f819a6658e6967f7db08b020a2e9406606"),
        guide="iLEAPPで自分のバックアップを選択し、レポートの出力先を指定します。ARM64版のWindowsではARM64向けを取得します。",
    ),
    "altstore": Tool(
        "AltStore Classic / AltServer", "アプリ管理", "自作のiPhoneアプリなど、インストール可能なIPAを自分の端末で動かします。",
        "altstoreio/AltStore", "https://faq.altstore.io/altstore-classic/how-to-install-altstore-windows",
        ("AltServer.exe",), installed_paths=(
            r"%ProgramFiles(x86)%\AltInstaller\AltServer\AltServer.exe",
            r"%ProgramFiles%\AltInstaller\AltServer\AltServer.exe"),
        guide="配布ページのWindows手順に沿って、先にAppleのiTunesとiCloudを準備します。Apple Accountの入力はAltServer側で行います。",
    ),
    "ipaget": Tool(
        "iPAGet", "アプリ管理", "App Storeのアプリ情報を調べ、扱えるIPAの内容を確認します。",
        "ipaget/ipaget", "https://github.com/ipaget/ipaget/releases/latest",
        ("iPAGet_1.0.0_windows-x64-portable.exe", "iPAGet.exe", "ipaget.exe"),
        asset=Asset("v1.0.0", "iPAGet_1.0.0_windows-x64-portable.exe", 5153792,
                    "455b197cae1edace6bc7fef3125325d0fe2e99c5099913a7ea43ec705ce24d98"),
        guide="アプリ情報やIPAをiPAGetで開きます。サインインが必要な操作はiPAGet側で行います。",
    ),
    "libimobiledevice": Tool(
        "libimobiledevice", "端末診断", "USB接続を確認し、iPhone・iPadの基本情報を読み取ります。",
        "libimobiledevice/libimobiledevice", "https://packages.msys2.org/packages/mingw-w64-ucrt-x86_64-libimobiledevice",
        ("idevice_id.exe",), installed_paths=(r"C:\msys64\ucrt64\bin\idevice_id.exe",
                                             r"C:\msys64\mingw64\bin\idevice_id.exe"),
        actions=("usb_devices", "usb_summary"),
        guide="MSYS2などでWindows版を用意し、idevice_id.exeを登録します。端末情報では同じフォルダのideviceinfo.exeを使います。",
    ),
    "go_ios": Tool(
        "go-ios", "端末診断", "USBで接続したiPhone・iPadの端末情報、バッテリー状態、ストレージを確認します。",
        "danielpaulus/go-ios", "https://github.com/danielpaulus/go-ios/releases/latest",
        ("ios.exe",), actions=("go_ios_list", "go_ios_info", "go_ios_battery", "go_ios_disk"),
        asset=Asset("v1.3.2", "go-ios-win.zip", 8824605,
                    "939c6bcaafed183a92afb9f79cc11b1f935fa6389bfc94d3902e3f52c4dff3fe"),
        guide="iPhoneをUSBで接続し、ロックを解除してPCを信頼します。端末を指定しない場合はgo-iosが認識した先頭の端末が対象です。",
    ),
    "iphone_files": Tool(
        "iPhoneファイル検査", "ファイル情報", "PC上のバックアップやIPA、IPSW、構成プロファイル、plistを点検します。",
        "", "https://support.apple.com/ja-jp/108809",
        actions=("list_backups", "inspect_ipa", "inspect_ipsw", "inspect_profile", "inspect_plist"),
        guide="機能を選び、PCにあるファイルやフォルダを指定します。検査は読み取りのみです。",
    ),
    "gpxstudio": Tool(
        "gpx.studio", "位置情報", "地図上でGPXの経路を作成・編集します。保存したGPXをiOSパネルで選んで表示できます。",
        "gpxstudio/gpx.studio", "https://gpx.studio/",
        guide="ブラウザで経路を作ってGPXを書き出し、iOSパネルの「位置情報 → GPXを再生」で選びます。",
    ),
}


def load_paths():
    try:
        values = json.loads(TOOL_SETTINGS.read_text(encoding="utf-8"))
        return {key: Path(value) for key, value in values.items() if key in TOOLS and isinstance(value, str)}
    except (OSError, ValueError, AttributeError):
        return {}


def save_path(key, path):
    values = load_paths()
    values[key] = path
    with NamedTemporaryFile(dir=TOOL_SETTINGS.parent, delete=False) as output:
        temp = Path(output.name)
        try:
            output.write(json.dumps({key: str(value) for key, value in values.items()},
                                    ensure_ascii=False, indent=2).encode("utf-8"))
        except OSError:
            output.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        temp.replace(TOOL_SETTINGS)
    finally:
        temp.unlink(missing_ok=True)


def host_arch():
    """Return "arm64" on Windows on ARM, "x64" everywhere else."""
    return "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "x64"


def selected_asset(tool):
    """Pick the native ARM64 download when one is registered, otherwise the x64 one."""
    if tool.asset is None:
        return None
    if host_arch() == "arm64" and tool.asset_arm64:
        return tool.asset_arm64
    return tool.asset


def tool_folder(key):
    tool = TOOLS[key]
    asset = selected_asset(tool)
    if tool.asset_arm64:
        return TOOL_FILES / key / f"{asset.version}-{host_arch()}"
    return TOOL_FILES / key / asset.version


def resolve_tool(key, paths):
    tool = TOOLS[key]
    if (configured := paths.get(key)) and configured.is_file():
        return configured
    if tool.asset and (folder := tool_folder(key)).is_dir():
        candidates = set(name.casefold() for name in tool.binaries)
        if installed := next((file for file in folder.rglob("*.exe") if file.name.casefold() in candidates), None):
            return installed
    for template in tool.installed_paths:
        expanded = Path(os.path.expandvars(template))
        root, *parts = expanded.parts
        if root == expanded.anchor and parts:
            found = sorted(file for file in Path(root).glob(str(Path(*parts))) if file.is_file())
            if found:
                return found[-1]
    for name in tool.binaries:
        if executable := find_program(name):
            return executable
    return None


def find_program(name):
    """Also recognise WinGet's executable aliases before the next app restart."""
    if local := os.environ.get("LOCALAPPDATA"):
        for directory in ("Microsoft/WinGet/Links", "Microsoft/WindowsApps"):
            candidate = Path(local) / directory / name
            if candidate.is_file():
                return candidate
    if executable := shutil.which(name):
        return Path(executable).absolute()
    return None
