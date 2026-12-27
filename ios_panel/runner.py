# SPDX-License-Identifier: GPL-3.0-or-later
"""Background processes, optional terminal mode, and independent output streams."""

import codecs
from contextlib import suppress
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import queue
import re
import signal
import subprocess
import tempfile
import threading

from .config import PYTHON, ROOT

CSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07]*(?:\x07|\x1b\\)")
WINDOWS = os.name == "nt"
HIDDEN = subprocess.CREATE_NO_WINDOW if WINDOWS else 0


@dataclass(eq=False)
class Job:
    label: str
    directory: tempfile.TemporaryDirectory
    terminal: bool = False
    process: subprocess.Popen | None = None
    stopping: threading.Event = field(default_factory=threading.Event)
    input_lock: threading.Lock = field(default_factory=threading.Lock)

    @property
    def stop_file(self):
        return Path(self.directory.name) / "stop"

class Runner:
    def __init__(self):
        self.events = queue.Queue()

    def launch(self, label, argv, *, cli=False, terminal=False, raw=None, secrets=(), gps=False, gps_route=None,
               env=None):
        if raw and (secrets or terminal):
            raise ValueError("端末ウィンドウまたは機密入力がある実行では標準出力の直接保存を選べません。")
        job = Job(label, tempfile.TemporaryDirectory(prefix="ios-panel-", ignore_cleanup_errors=True), terminal)
        child_env = dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1")
        child_env.pop("PYTHONHOME", None)
        child_env.pop("PYTHONPATH", None)
        child_env.update(env or {})
        if cli:
            route_file = None
            if gps_route is not None:
                route_file = job.stop_file.with_name("route.json")
                try:
                    route_file.write_text(json.dumps(gps_route, ensure_ascii=False), encoding="utf-8")
                except OSError:
                    job.directory.cleanup()
                    raise
            child_env["IOS_PANEL_JOB"] = json.dumps({
                "argv": argv, "stop": str(job.stop_file),
                "terminal": terminal, "gps": gps, "redact": bool(secrets),
                "route": str(route_file) if route_file else None,
            }, ensure_ascii=False)
            argv = [str(PYTHON), "-u", "-m", "ios_panel.worker"]
        child_env["PYTHONIOENCODING"] = "utf-8"
        threading.Thread(target=self._run, args=(job, argv, child_env, raw, bool(secrets)), daemon=True).start()
        return job

    def _run(self, job, argv, env, raw, suppress_output):
        readers = []
        out = None
        code = 1
        try:
            if raw:
                out = open(raw, "wb")
            job.process = subprocess.Popen(
                argv, cwd=ROOT, env=env,
                creationflags=(subprocess.CREATE_NEW_CONSOLE if job.terminal and WINDOWS else HIDDEN),
                stdin=None if job.terminal else subprocess.PIPE,
                stdout=None if job.terminal else (out or subprocess.PIPE),
                stderr=None if job.terminal else subprocess.PIPE,
            )
            self.events.put((job, "started", None))
            for source, stream in (("stdout", job.process.stdout), ("stderr", job.process.stderr)):
                if stream is not None:
                    reader = threading.Thread(target=self._read, args=(job, source, stream, suppress_output), daemon=True)
                    readers.append(reader)
                    reader.start()
            code = job.process.wait()
            for reader in readers:
                reader.join()
        except (OSError, ValueError) as error:
            self.events.put((job, "error", str(error)))
        finally:
            with suppress(OSError, ValueError):
                if out is not None:
                    out.close()
            with job.input_lock, suppress(OSError, ValueError):
                if job.process and job.process.stdin:
                    job.process.stdin.close()
            with suppress(OSError):
                job.directory.cleanup()
            self.events.put((job, "done", code))

    def _read(self, job, source, stream, suppress_output):
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        with stream:
            while chunk := stream.read1(8192):
                if not suppress_output:
                    data = decoder.decode(chunk)
                    if data:
                        self.events.put((job, source, data))
            if not suppress_output and (data := decoder.decode(b"", final=True)):
                self.events.put((job, source, data))

    def input(self, job, value=None):
        def send():
            with job.input_lock:
                stream = job.process.stdin if job.process else None
                if not stream or stream.closed:
                    return
                try:
                    if value is None:
                        stream.close()
                    else:
                        stream.write((value + "\n").encode("utf-8"))
                        stream.flush()
                except (BrokenPipeError, OSError, ValueError):
                    pass

        threading.Thread(target=send, daemon=True).start()

    def stop(self, job):
        if job.stopping.is_set():
            return
        job.stopping.set()

        def cancel():
            try:
                job.stop_file.touch()
            except OSError:
                return
            for _ in range(35):
                process = job.process
                if process and process.poll() is not None:
                    return
                threading.Event().wait(0.1)
            process = job.process
            if process is None or process.poll() is not None:
                return
            if WINDOWS:
                taskkill = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/taskkill.exe"
                try:
                    subprocess.run([str(taskkill), "/PID", str(process.pid), "/T", "/F"], creationflags=HIDDEN,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                except OSError:
                    pass
                if process.poll() is None:
                    with suppress(OSError):
                        process.kill()
            else:
                process.send_signal(signal.SIGTERM)

        threading.Thread(target=cancel, daemon=True).start()
