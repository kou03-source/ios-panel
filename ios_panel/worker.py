# SPDX-License-Identifier: GPL-3.0-or-later
"""Run the pinned CLI in a subprocess. Its argument vector arrives outside the command line."""

import _thread
import asyncio
import json
import os
from pathlib import Path
import sys
import threading


def wait_for_stop(path, loop, finished):
    while not finished.wait(0.12):
        if path.exists():
            if loop.is_running():
                def cancel():
                    for task in asyncio.all_tasks(loop):
                        task.cancel()

                loop.call_soon_threadsafe(cancel)
            else:
                _thread.interrupt_main()
            return


def main():
    job = json.loads(os.environ.pop("IOS_PANEL_JOB"))
    stop = Path(job["stop"])
    if stop.exists():
        return 130
    if config_file := job.get("route"):
        from .gps_route import prepare_timed_gpx

        try:
            route = json.loads(Path(config_file).read_text(encoding="utf-8"))
            track = stop.with_name("timed-route.gpx")
            prepare_timed_gpx(route, track)
        except (OSError, ValueError) as error:
            print(f"移動ルートを準備できませんでした。{error}", file=sys.stderr)
            return 1
        if stop.exists():
            return 130
        job["argv"].extend(("--", str(track), "0"))
        print("ルートを準備しました。端末で移動を開始します。", flush=True)
    sys.argv = ["pymobiledevice3", *job["argv"]]
    from pymobiledevice3 import __main__ as cli
    from pymobiledevice3.cli import cli_common

    if os.environ.pop("IOS_PANEL_COMPATIBLE_MIRROR", "") == "1":
        from .mirror_video import install_compatible_mirror

        install_compatible_mirror()

    finished = threading.Event()
    if job["gps"]:
        async def hold():
            print("IOS_PANEL_GPS_READY", flush=True)
            await asyncio.Event().wait()

        cli_common.OSUTILS.wait_return = hold
    if stop.exists():
        return 130
    threading.Thread(target=wait_for_stop, args=(stop, cli_common.cli_loop, finished), daemon=True).start()
    code = 1
    try:
        code = int(cli.main())
    except SystemExit as error:
        code = int(error.code or 0) if isinstance(error.code, (int, type(None))) else 1
    except KeyboardInterrupt:
        code = 130
    except Exception as error:
        if job["redact"]:
            print(f"{type(error).__name__}（機密入力のため詳細を省略）", file=sys.stderr)
        else:
            raise
    finally:
        finished.set()
        if job["terminal"] and not stop.exists():
            try:
                print(f"\n終了コード {code}。Enter を押してウィンドウを閉じます。")
                input()
            except (EOFError, KeyboardInterrupt):
                pass
    return code


if __name__ == "__main__":
    sys.exit(main())
