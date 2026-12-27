# SPDX-License-Identifier: GPL-3.0-or-later
"""Fetch a pinned portable release without starting it."""

import argparse
from contextlib import suppress
import hashlib
import os
from pathlib import Path, PurePosixPath
import shutil
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile

from .tool_catalog import TOOLS, selected_asset, tool_folder


def fetch_asset(url, asset, target):
    request = Request(url, headers={"User-Agent": "iOSPanelDesktop/1.2"})
    total = 0
    digest = hashlib.sha256()
    progress = 0
    with urlopen(request, timeout=20) as response, target.open("xb") as output:
        while block := response.read(1024 * 1024):
            total += len(block)
            if total > asset.size:
                raise ValueError("配布ファイルのサイズが登録値を超えています。")
            output.write(block)
            digest.update(block)
            if (percent := total * 100 // asset.size) >= progress + 10:
                progress = percent
                print(f"ダウンロード {percent}%", flush=True)
    if total != asset.size or digest.hexdigest() != asset.sha256:
        raise ValueError("公開されているファイルサイズまたはSHA-256と一致しません。")


def extract_archive(source, folder):
    with ZipFile(source) as archive:
        for entry in archive.infolist():
            path = PurePosixPath(entry.filename)
            if (path.is_absolute() or any(part.endswith((".", " ")) for part in path.parts)
                    or "\\" in entry.filename or ":" in entry.filename):
                raise ValueError("ZIPに展開先の外を指すファイルがあります。")
            if not path.parts:
                continue
            target = folder.joinpath(*path.parts)
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(entry) as incoming, target.open("xb") as outgoing:
                    shutil.copyfileobj(incoming, outgoing)


def prepare(key):
    tool = TOOLS[key]
    asset = selected_asset(tool)
    folder = tool_folder(key)
    names = {item.casefold() for item in tool.binaries}
    if folder.is_dir():
        if not any(file.name.casefold() in names for file in folder.rglob("*.exe")):
            raise ValueError("以前取得したフォルダに実行ファイルがありません。配布ページから準備し、実行ファイルを登録してください。")
        print(f"準備済み {folder}")
        return
    folder.parent.mkdir(parents=True, exist_ok=True)
    url = f"{tool.github}/releases/download/{asset.version}/{asset.filename}"
    print(f"{tool.name} {asset.version} を取得しています。", flush=True)
    with TemporaryDirectory(prefix=".download-", dir=folder.parent, ignore_cleanup_errors=True) as temporary:
        stage = Path(temporary)
        downloaded = stage / asset.filename
        fetch_asset(url, asset, downloaded)
        payload = stage / "payload"
        payload.mkdir()
        if downloaded.suffix.lower() == ".zip":
            print("ファイルを展開しています。", flush=True)
            extract_archive(downloaded, payload)
        else:
            downloaded.rename(payload / asset.filename)
        executables = list(payload.rglob("*.exe"))
        if not any(file.name.casefold() in names for file in executables):
            raise ValueError("配布ファイル内で対象の実行ファイルを見つけられませんでした。")
        if os.name == "nt":
            for file in executables:
                with suppress(OSError):
                    Path(str(file) + ":Zone.Identifier").write_text(
                        "[ZoneTransfer]\nZoneId=3\nHostUrl=" + url + "\n", encoding="ascii")
        try:
            payload.rename(folder)
        except OSError:
            if not folder.is_dir():
                raise
    print(f"準備できました。  {folder}", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("tool", choices=[key for key, tool in TOOLS.items() if tool.asset])
    options = parser.parse_args()
    try:
        prepare(options.tool)
    except (OSError, ValueError, BadZipFile) as error:
        print(f"取得できませんでした。{error}", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
