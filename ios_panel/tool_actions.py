# SPDX-License-Identifier: GPL-3.0-or-later
"""Argument lists for the file and device operations exposed by the GUI."""

from dataclasses import dataclass
from math import isfinite
import re

PHOTO_FILES = ("画像", "*.heic *.heif *.jpg *.jpeg *.png *.webp *.tif *.tiff")
MEDIA_FILES = ("動画・音声", "*.mov *.mp4 *.m4v *.mp3 *.m4a *.wav *.avi *.mkv *.webm")


@dataclass(frozen=True)
class Operation:
    name: str
    description: str
    source_filter: tuple[str, str] | None = None
    suffix: str = ""
    folder: bool = False
    companion_filter: tuple[str, str] | None = None
    fields: tuple[tuple[str, str, str], ...] = ()


OPERATIONS = {
    "heic_jpg": Operation("HEIC写真をJPEGに変換", "画像を開きやすいJPEG形式で保存します。", PHOTO_FILES, ".jpg"),
    "heic_png": Operation("HEIC写真をPNGに変換", "可逆圧縮のPNG形式で保存します。", PHOTO_FILES, ".png"),
    "mov_mp4": Operation("MOV動画をMP4に変換", "H.264とAACを使い、PCやブラウザで再生しやすい形式で保存します。", MEDIA_FILES, ".mp4"),
    "video_audio": Operation("動画の音声を取り出す", "動画の最初の音声トラックをM4Aとして保存します。", MEDIA_FILES, ".m4a"),
    "media_info": Operation("動画・音声の情報を見る", "再生時間、解像度、動画と音声の形式などを表示します。", MEDIA_FILES),
    "video_clip": Operation("動画の一部を切り出す", "開始と終了を秒、または分:秒で指定し、選んだ区間をMP4で保存します。",
                            MEDIA_FILES, ".mp4", fields=(("start", "開始", "0"), ("end", "終了", "10"))),
    "video_frame": Operation("動画から静止画を保存", "秒、または分:秒で指定した位置の映像を1枚、PNGで保存します。",
                             MEDIA_FILES, ".png", fields=(("start", "時刻", "1"),)),
    "image_info": Operation("写真・動画の撮影情報を見る", "ファイルに記録されている機種名、撮影日時、解像度などを表示します。",
                            ("写真・動画", PHOTO_FILES[1] + " " + MEDIA_FILES[1])),
    "usb_devices": Operation("USB接続端末を調べる", "USBで認識されているiPhone・iPadの識別子を一覧表示します。"),
    "usb_summary": Operation("USB端末情報を読み取る", "上部で選んだ端末の基本情報を、libimobiledeviceで読み取ります。"),
    "live_pair": Operation("Live Photosの写真と動画を照合", "静止画とMOVに記録された識別子を比較します。",
                           PHOTO_FILES, companion_filter=("Live Photosの動画", "*.mov")),
    "go_ios_list": Operation("USB接続を確認", "go-iosで接続されている端末の一覧を取得します。"),
    "go_ios_info": Operation("iPhoneの基本情報を見る", "上部で選んだ端末のUSB経由で取得できる情報を表示します。"),
    "go_ios_battery": Operation("バッテリー状態を見る", "充電状態などを端末から取得します。"),
    "go_ios_disk": Operation("端末のストレージを見る", "端末のストレージ情報を表示します。"),
    "handbrake_1080": Operation("1080p向けMP4に変換", "HandBrakeのFast 1080p30で、最大1080pのMP4に変換します。", MEDIA_FILES, ".mp4"),
    "handbrake_720": Operation("720p向けMP4に変換", "HandBrakeのFast 720p30で、最大720pのMP4に変換します。", MEDIA_FILES, ".mp4"),
    "mediainfo_hdr": Operation("HDR・コーデック情報を確認", "HDR方式、色空間、映像・音声の詳細を表示します。", MEDIA_FILES),
    "inspect_ipa": Operation("IPAのアプリ情報を確認", "IPAを選ぶとアプリ名、バンドルID、バージョン、最小OSなどが分かります。",
                             ("iPhoneアプリ", "*.ipa")),
    "inspect_ipsw": Operation("IPSWのOS・対応機種を確認", "IPSWのビルド情報を読み取り、対応する機種の識別子を表示します。",
                              ("iPhoneファームウェア", "*.ipsw")),
    "inspect_profile": Operation("構成プロファイルを確認", "XML・バイナリplistの.mobileconfigから、名前・組織・設定の種類を読み取ります。",
                                 ("構成プロファイル", "*.mobileconfig")),
    "inspect_plist": Operation("plistの項目を確認", "XML・バイナリplistの最上位の項目名とデータ型を表示します。", ("plist", "*.plist")),
    "list_backups": Operation("PC上のiPhoneバックアップを探す", "端末名、バックアップ日時、暗号化の状態、保存先を確認します。"
                              "フォルダが未指定の場合はWindowsの標準の保存先を探します。", folder=True),
}


def parse_time(text):
    parts = text.strip().split(":")
    if len(parts) > 3 or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", parts[-1]) or any(
            not re.fullmatch(r"[0-9]+", part) for part in parts[:-1]):
        raise ValueError("時刻は 12.5、01:30、または 00:01:30.5 の形式で入力してください。")
    try:
        values = [float(part) for part in parts]
        seconds = sum(value * 60 ** degree for degree, value in enumerate(reversed(values)))
    except OverflowError:
        seconds = float("inf")
    if not isfinite(seconds) or (len(values) > 1 and any(value >= 60 for value in values[1:])):
        raise ValueError("時刻の分・秒と入力範囲を確認してください。")
    return seconds


def command_args(action, executable, *, source=None, output=None, strip=False, udid=None, companion=None,
                 start="", end=""):
    exe = str(executable)
    infile = str(source)
    outfile = [str(output)] if output is not None else []
    if action in ("heic_jpg", "heic_png"):
        jpeg_quality = ["-quality", "93"] if action == "heic_jpg" else []
        return [exe, infile + "[0]", "-auto-orient", *(["-strip"] if strip else []), *jpeg_quality, *outfile]
    if action in ("mov_mp4", "video_audio", "video_clip", "video_frame"):
        common = [exe, "-hide_banner", "-nostdin", "-n", "-protocol_whitelist", "file,pipe"]
        t0 = None
        if action in ("video_clip", "video_frame"):
            t0 = parse_time(start)
            common.extend(("-abort_on", "empty_output", "-ss", f"{t0:.6f}"))
        common.extend(("-i", infile))
        if action == "video_audio":
            return [*common, "-map", "0:a:0", "-vn", "-c:a", "aac", "-b:a", "192k", *outfile]
        if action == "video_frame":
            return [*common, "-map", "0:v:0", "-frames:v", "1", "-c:v", "png", "-update", "1", *outfile]
        if action == "video_clip":
            t1 = parse_time(end)
            if t1 <= t0:
                raise ValueError("終了は開始より後の時刻を指定してください。")
            common.extend(("-t", f"{t1-t0:.6f}"))
        return [*common, "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264", "-crf", "21",
                "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-pix_fmt", "yuv420p", "-c:a", "aac",
                "-movflags", "+faststart", *outfile]
    if action == "media_info":
        return [exe, "-v", "error", "-protocol_whitelist", "file,pipe", "-show_entries",
                "format=format_name,duration,size:stream=codec_name,codec_type,width,height,r_frame_rate,channels",
                "-of", "json", "-i", infile]
    if action == "image_info":
        return [exe, "-s", "-G1", "-FileName", "-MIMEType", "-ImageSize", "-Make", "-Model",
                "-DateTimeOriginal", "-Orientation", "-Duration", "-VideoFrameRate", infile]
    if action == "usb_devices":
        return [exe, "-l"]
    if action == "usb_summary":
        return [exe, "-s", *(["-u", udid] if udid else [])]
    if action == "live_pair":
        return [exe, "-j", "-G1", "-Apple:ContentIdentifier", "-Keys:ContentIdentifier", infile, str(companion)]
    if action == "go_ios_list":
        return [exe, "list"]
    go_ios_commands = {"go_ios_info": ["info", "lockdown"], "go_ios_battery": ["batterycheck"],
                       "go_ios_disk": ["diskspace"]}
    if action in go_ios_commands:
        return [exe, *go_ios_commands[action], *([f"--udid={udid}"] if udid else [])]
    if action in ("handbrake_1080", "handbrake_720"):
        preset = "Fast 1080p30" if action == "handbrake_1080" else "Fast 720p30"
        return [exe, "-i", infile, "--preset", preset, "-o", *outfile]
    if action == "mediainfo_hdr":
        return [exe, "--Output=JSON", infile]
    raise ValueError(f"不明な操作 {action}")
