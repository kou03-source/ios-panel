# SPDX-License-Identifier: GPL-3.0-or-later
"""Read local Apple file metadata without extracting or executing its contents."""

import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import plistlib
from zipfile import BadZipFile, ZipFile
from xml.parsers.expat import ExpatError

MAX_PLIST_BYTES = 32 * 1024 * 1024
PLIST_ERRORS = (ValueError, TypeError, OverflowError, plistlib.InvalidFileException, ExpatError)
LOCAL_ACTIONS = ("inspect_ipa", "inspect_ipsw", "inspect_profile", "inspect_plist", "list_backups")


def load_plist(stream):
    data = stream.read(MAX_PLIST_BYTES + 1)
    if len(data) > MAX_PLIST_BYTES:
        raise ValueError("情報ファイルが32 MBを超えています。")
    try:
        return plistlib.loads(data)
    except PLIST_ERRORS:
        raise ValueError("XMLまたはバイナリ形式のplistを読み取れません。") from None


def load_dictionary(stream):
    result = load_plist(stream)
    if not isinstance(result, dict):
        raise ValueError("情報ファイルの構造が一致しません。")
    return result


def optional_metadata(path):
    try:
        with path.open("rb") as source:
            return load_dictionary(source)
    except (OSError, ValueError):
        return {}


def line(label, value):
    if isinstance(value, datetime):
        aware = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        value = aware.astimezone().strftime("%Y/%m/%d %H:%M:%S")
    if isinstance(value, (str, int, float)) and value != "":
        display = str(value).replace("\n", " ").replace("\r", " ")
        print(f"{label}　{display[:512]}")


def inspect_ipa(path):
    with ZipFile(path) as archive:
        apps = [item for item in archive.infolist()
                if len(parts := item.filename.split("/")) == 3
                and parts[0] == "Payload" and parts[1].endswith(".app") and parts[2] == "Info.plist"]
        if not apps:
            raise ValueError("IPAにアプリ本体のInfo.plistがありません。")
        for item in apps:
            with archive.open(item) as source:
                info = load_dictionary(source)
            print()
            line("アプリ", info.get("CFBundleDisplayName") or info.get("CFBundleName") or item.filename.split("/")[1])
            for key, label in (("CFBundleIdentifier", "バンドルID"), ("CFBundleShortVersionString", "バージョン"),
                               ("CFBundleVersion", "ビルド"), ("MinimumOSVersion", "最小OS")):
                line(label, info.get(key))


def inspect_ipsw(path):
    with ZipFile(path) as archive:
        try:
            with archive.open("BuildManifest.plist") as source:
                info = load_dictionary(source)
        except KeyError:
            raise ValueError("IPSWにBuildManifest.plistがありません。") from None
    line("OSバージョン", info.get("ProductVersion"))
    line("OSビルド", info.get("ProductBuildVersion"))
    models = info.get("SupportedProductTypes")
    if isinstance(models, list):
        line("対応機種の識別子", " / ".join(model for model in models if isinstance(model, str)))
    if isinstance(builds := info.get("BuildIdentities"), list):
        line("構成数", len(builds))


def inspect_profile(path):
    try:
        with path.open("rb") as source:
            info = load_dictionary(source)
    except ValueError:
        raise ValueError("XML・バイナリplist形式の構成プロファイルを読み取れません。CMS署名付き形式は対象外です。") from None
    if info.get("PayloadType") != "Configuration":
        raise ValueError("構成プロファイルの情報が見つかりません。")
    for key, label in (("PayloadDisplayName", "名前"), ("PayloadIdentifier", "識別子"), ("PayloadOrganization", "組織")):
        line(label, info.get(key))
    if isinstance(payloads := info.get("PayloadContent"), list):
        print(f"\n設定の種類（{len(payloads)} 件）")
        for index, item in enumerate(payloads, 1):
            if isinstance(item, dict):
                label = item.get("PayloadDisplayName") or f"設定 {index}"
                line(label if isinstance(label, str) else f"設定 {index}", item.get("PayloadType"))


def inspect_plist(path):
    with path.open("rb") as source:
        value = load_plist(source)
    line("構造", type(value).__name__)
    if isinstance(value, dict):
        line("最上位の項目数", len(value))
        for key, item in sorted(value.items()):
            line(key, type(item).__name__)
    if isinstance(value, list):
        line("最上位の要素数", len(value))


def default_backup_roots():
    paths = []
    if profile := os.environ.get("USERPROFILE"):
        paths.append(Path(profile) / "Apple/MobileSync/Backup")
    if appdata := os.environ.get("APPDATA"):
        paths.append(Path(appdata) / "Apple Computer/MobileSync/Backup")
    return paths


def list_backups(path=None):
    roots = [path] if path else default_backup_roots()
    visited = set()
    found = 0
    for root in roots:
        if not root.is_dir():
            continue
        candidates = [root] if (root / "Info.plist").is_file() else sorted(child for child in root.iterdir() if child.is_dir())
        for candidate in candidates:
            location = candidate.resolve()
            if location in visited:
                continue
            visited.add(location)
            info = optional_metadata(candidate / "Info.plist")
            if not any(key in info for key in ("Product Type", "Device Name", "Last Backup Date")):
                continue
            manifest = optional_metadata(candidate / "Manifest.plist")
            encrypted = manifest.get("IsEncrypted")
            found += 1
            print(f"\nバックアップ {found}")
            line("端末", info.get("Device Name") or info.get("Display Name"))
            line("機種の識別子", info.get("Product Type"))
            line("OSバージョン", info.get("Product Version"))
            line("バックアップ日時", info.get("Last Backup Date"))
            line("暗号化", "あり" if encrypted is True else "なし" if encrypted is False else "不明")
            line("保存先", str(location))
    if not found:
        print("読み取れるバックアップが見つかりませんでした。別の保存先にある場合はフォルダを選んでください。")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=LOCAL_ACTIONS)
    parser.add_argument("path", type=Path, nargs="?")
    args = parser.parse_args()
    if args.action != "list_backups" and args.path is None:
        parser.error("ファイルを選んでください。")
    if args.path:
        line("読み取り先", str(args.path))
    try:
        actions = {"inspect_ipa": inspect_ipa, "inspect_ipsw": inspect_ipsw, "inspect_profile": inspect_profile,
                   "inspect_plist": inspect_plist, "list_backups": list_backups}
        actions[args.action](args.path)
    except (OSError, ValueError, BadZipFile, RuntimeError) as error:
        print(f"読み取れませんでした。{error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
