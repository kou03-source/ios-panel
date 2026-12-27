# SPDX-License-Identifier: GPL-3.0-or-later
"""Interactive Web Mercator map with an offline coastline and on-demand street tiles."""

from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from functools import lru_cache
import json
from math import asinh, atan, ceil, degrees, floor, log2, pi, radians, sinh, tan
from pathlib import Path
import tempfile
import time
import tkinter as tk
from tkinter import ttk
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import webbrowser

from .config import ROOT
from .gps_route import read_gpx_preview

TILE_SIZE = 256
TOKYO = (35.68124, 139.76712)
MERCATOR_LIMIT = 85.05112878
TILE_CACHE = ROOT / ".map-cache"
PNG_HEADER = b"\x89PNG\r\n\x1a\n"
JAPAN_CITIES = (
    ("東京", 35.686963, 139.749462), ("大阪", 34.691095, 135.503754),
    ("京都", 35.031938, 135.748052), ("札幌", 43.06, 141.35),
    ("仙台", 38.27, 140.87), ("名古屋", 35.18, 136.91), ("広島", 34.39, 132.46),
    ("福岡", 33.59, 130.40), ("那覇", 26.21, 127.68),
)


def project(latitude, longitude):
    lat = radians(max(-MERCATOR_LIMIT, min(MERCATOR_LIMIT, latitude)))
    return (longitude + 180) / 360, (1 - asinh(tan(lat)) / pi) / 2


def unproject(x, y):
    return degrees(atan(sinh(pi * (1 - 2 * min(1, max(0, y)))))), (x % 1) * 360 - 180


def wrapped(x, center):
    return x + round(center - x)


@lru_cache(maxsize=1)
def land_shapes():
    land = Path(__file__).with_name("map_land.json")
    rings = json.loads(land.read_text(encoding="utf-8"))
    shapes = []
    for ring in rings:
        points = [project(lat, lon) for lon, lat in ring]
        xs, ys = zip(*points)
        shapes.append((min(xs), min(ys), max(xs), max(ys), points))
    return shapes


def tile_expiration(headers, now):
    directives = [part.strip().lower() for part in headers.get("Cache-Control", "").split(",")]
    if "no-store" in directives:
        return None
    if "no-cache" in directives:
        return now
    for directive in directives:
        if directive.startswith("max-age="):
            try:
                return now + max(0, int(directive.split("=", 1)[1].strip('"')) - int(headers.get("Age", "0")))
            except ValueError:
                break
    if value := headers.get("Expires"):
        try:
            return parsedate_to_datetime(value).timestamp()
        except (ValueError, OverflowError):
            pass
    return now + 7 * 86400


def fetch_tile(key, online=True):
    zoom, column, row = key
    storage = TILE_CACHE / str(zoom) / str(column) / f"{row}.tile"
    cached, info = None, {}
    try:
        with storage.open("rb") as stream:
            info = json.loads(stream.readline(8192))
            cached = stream.read(1024 * 1024)
        if not isinstance(info, dict) or not cached.startswith(PNG_HEADER):
            cached, info = None, {}
    except (OSError, ValueError):
        pass
    now = time.time()
    if not online or (cached and info.get("expiry", 0) > now):
        return cached
    headers = {"User-Agent": "iOSPanelDesktop/1.1 (Windows; interactive map)"}
    for cache_key, header in (("etag", "If-None-Match"), ("modified", "If-Modified-Since")):
        if cached and info.get(cache_key):
            headers[header] = info[cache_key]
    request = Request(f"https://tile.openstreetmap.org/{zoom}/{column}/{row}.png", headers=headers)
    try:
        with urlopen(request, timeout=4) as response:
            metadata = response.headers
            data = response.read(1024 * 1024)
    except HTTPError as error:
        if error.code != 304 or not cached:
            return cached
        metadata, data = error.headers, cached
    except OSError:
        return cached
    if not data.startswith(PNG_HEADER):
        return cached
    if (expiry := tile_expiration(metadata, now)) is None:
        try:
            storage.unlink(missing_ok=True)
        except OSError:
            pass
        return data
    details = {"expiry": expiry, "etag": metadata.get("ETag", info.get("etag")),
               "modified": metadata.get("Last-Modified", info.get("modified"))}
    try:
        storage.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=storage.parent, delete=False) as output:
            temp = Path(output.name)
            output.write(json.dumps(details).encode("ascii") + b"\n" + data)
        try:
            temp.replace(storage)
        finally:
            temp.unlink(missing_ok=True)
    except OSError:
        pass
    return data


class LocationMap(ttk.Frame):
    def __init__(self, parent, on_pick, *, online=True):
        super().__init__(parent, style="Panel.TFrame")
        self.on_pick = on_pick
        self.online = online
        self.center = project(*TOKYO)
        self.zoom = 11
        self.marker = None
        self.route = []
        self.images = OrderedDict()
        self.failed = {}
        self.pending = {}
        self.online_retry = 0
        self.executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="ios-panel-map")
        self._scheduled = self._poll_timer = self._track_timer = None
        self._track_future = None
        self._drag = None
        self._points = None
        self.canvas = tk.Canvas(self, bg="#dceef6", width=540, height=350, bd=0, highlightthickness=0,
                                cursor="crosshair", takefocus=True)
        self.canvas.pack(fill="both", expand=True)
        controls = ttk.Frame(self, padding=4)
        controls.place(x=10, y=10)
        ttk.Button(controls, text="＋", width=3, command=lambda: self.change_zoom(1)).pack(side="left")
        ttk.Button(controls, text="−", width=3, command=lambda: self.change_zoom(-1)).pack(side="left", padx=3)
        ttk.Button(controls, text="日本全体", command=lambda: self.focus_location(36.6, 138, 5)).pack(side="left")
        footer = ttk.Frame(self, style="Panel.TFrame")
        footer.pack(fill="x")
        self.layer = tk.StringVar(value="簡易地図")
        ttk.Label(footer, textvariable=self.layer, style="Panel.TLabel", padding=(0, 3)).pack(side="left")
        ttk.Button(footer, text="© OpenStreetMap contributors",
                   command=lambda: webbrowser.open("https://www.openstreetmap.org/copyright")).pack(side="right")
        self.canvas.bind("<Configure>", lambda _event: self._schedule(100))
        self.canvas.bind("<Map>", lambda _event: self._schedule(0))
        self.canvas.bind("<Unmap>", lambda _event: self._cancel_unused(set()))
        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._pan)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self.canvas.bind("<MouseWheel>", self._wheel)
        self.canvas.bind("<Key-plus>", lambda _event: self.change_zoom(1))
        self.canvas.bind("<Key-minus>", lambda _event: self.change_zoom(-1))
        for key, dx, dy in [("Left", -60, 0), ("Right", 60, 0), ("Up", 0, -60), ("Down", 0, 60)]:
            self.canvas.bind(f"<Key-{key}>", lambda _event, x=dx, y=dy: self._move(x, y))

    def destroy(self):
        for timer in (self._scheduled, self._poll_timer, self._track_timer):
            if timer is not None:
                self.after_cancel(timer)
        self.executor.shutdown(wait=False, cancel_futures=True)
        super().destroy()

    def _bounds(self):
        size = TILE_SIZE * 2 ** self.zoom
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        return self.center[0] * size - width / 2, self.center[1] * size - height / 2, width, height, size

    def _schedule(self, delay):
        if self._scheduled is not None:
            self.after_cancel(self._scheduled)
        self._scheduled = self.after(delay, self._request)

    def _move(self, dx, dy):
        size = TILE_SIZE * 2 ** self.zoom
        x, y = self.center
        self.center = ((x + dx / size) % 1, min(1, max(0, y + dy / size)))
        self._paint()
        self._schedule(130)

    def _press(self, event):
        self.canvas.focus_set()
        self._drag = (event.x, event.y, self.center)

    def _pan(self, event):
        if self._drag:
            x, y, center = self._drag
            if abs(event.x - x) + abs(event.y - y) > 5:
                self.center = center
                self._move(x - event.x, y - event.y)

    def _release(self, event):
        if self._drag:
            x, y, center = self._drag
            if self.center == center and abs(event.x - x) + abs(event.y - y) <= 5:
                left, top, _, _, size = self._bounds()
                self.on_pick(*unproject((left + event.x) / size, (top + event.y) / size))
        self._drag = None
        self._schedule(80)

    def _wheel(self, event):
        if event.delta:
            self.change_zoom(1 if event.delta > 0 else -1, (event.x, event.y))
        return "break"

    def change_zoom(self, delta, cursor=None):
        zoom = min(19, max(2, self.zoom + delta))
        if zoom == self.zoom:
            return
        if cursor:
            _, _, width, height, size = self._bounds()
            factor = (1 - 2 ** (self.zoom - zoom)) / size
            x, y = self.center
            self.center = ((x + (cursor[0] - width / 2) * factor) % 1,
                           min(1, max(0, y + (cursor[1] - height / 2) * factor)))
        self.zoom = zoom
        self._paint()
        self._schedule(130)

    def set_marker(self, point):
        self.marker = project(*point) if point else None
        self._paint()

    def focus_location(self, latitude, longitude, zoom=13):
        self.center = project(latitude, longitude)
        self.zoom = zoom
        self._paint()
        self._schedule(80)

    def load_track(self, filename, callback):
        if self._track_future:
            self._track_future.cancel()
        if self._track_timer is not None:
            self.after_cancel(self._track_timer)
            self._track_timer = None
        if not filename:
            return
        self._track_future = self.executor.submit(read_gpx_preview, filename)

        def done():
            self._track_timer = None
            if not self._track_future.done():
                self._track_timer = self.after(100, done)
                return
            try:
                preview = self._track_future.result()
            except (ValueError, OSError) as error:
                callback(None, f"GPXを表示できません。{error}")
            else:
                callback(preview, None)

        self._track_timer = self.after(50, done)

    def show_track(self, segments, *, fit=True):
        self.route = [[project(*point) for point in segment] for segment in segments]
        points = [point for segment in self.route for point in segment]
        if not points or not fit:
            self._paint()
            return
        first = points[0][0]
        xs, ys = zip(*[(wrapped(x, first), y) for x, y in points])
        self.center = (((min(xs) + max(xs)) / 2) % 1, (min(ys) + max(ys)) / 2)
        _, _, width, height, _ = self._bounds()
        size = min(max(180, width - 90) / max(1e-7, max(xs) - min(xs)),
                   max(150, height - 85) / max(1e-7, max(ys) - min(ys)))
        self.zoom = max(2, min(16, floor(log2(size / TILE_SIZE))))
        self._paint()
        self._schedule(80)

    def _tiles(self, bounds):
        left, top, width, height, _ = bounds
        side = 2 ** self.zoom
        for column in range(floor(left / TILE_SIZE), ceil((left + width) / TILE_SIZE)):
            for row in range(max(0, floor(top / TILE_SIZE)), min(side, ceil((top + height) / TILE_SIZE))):
                yield (self.zoom, column % side, row), column * TILE_SIZE - left, row * TILE_SIZE - top

    def _cancel_unused(self, visible):
        for key, future in list(self.pending.items()):
            if key not in visible and future.cancel():
                self.pending.pop(key)

    def _request(self):
        self._scheduled = None
        if not self.canvas.winfo_ismapped():
            return
        keys = [key for key, _, _ in self._tiles(self._bounds())]
        self._cancel_unused(set(keys))
        now = time.monotonic()
        if self.online:
            for key in keys:
                if key not in self.images and key not in self.pending and self.failed.get(key, 0) <= now:
                    self.pending[key] = self.executor.submit(fetch_tile, key, now >= self.online_retry)
        if self.pending and self._poll_timer is None:
            self._poll_timer = self.after(90, self._poll)
        self._paint()

    def _poll(self):
        self._poll_timer = None
        updated = False
        for key, future in list(self.pending.items()):
            if not future.done():
                continue
            self.pending.pop(key)
            try:
                data = future.result()
                if data:
                    self.images[key] = tk.PhotoImage(master=self, data=data)
                    if len(self.images) > 150:
                        self.images.popitem(last=False)
                    updated = True
                    continue
            except (OSError, ValueError, tk.TclError):
                pass
            self.failed[key] = time.monotonic() + 30
            self.online_retry = time.monotonic() + 10
        if updated or not self.pending:
            self._paint()
        if self.pending:
            self._poll_timer = self.after(90, self._poll)

    def _paint(self):
        c = self.canvas
        if not c.winfo_ismapped():
            return
        bounds = self._bounds()
        left, top, width, height, size = bounds
        c.delete("all")
        tiles = list(self._tiles(bounds))
        detailed = bool(tiles) and all(key in self.images for key, _, _ in tiles)
        if not detailed:
            for minimum_x, minimum_y, maximum_x, maximum_y, ring in land_shapes():
                if minimum_y * size > top + height or maximum_y * size < top:
                    continue
                for offset in (-1, 0, 1):
                    if (minimum_x + offset) * size > left + width or (maximum_x + offset) * size < left:
                        continue
                    coords = [value for x, y in ring for value in ((x + offset) * size - left, y * size - top)]
                    c.create_polygon(coords, fill="#f0f2e6", outline="#b0c9bf")
        for key, x, y in tiles:
            if key in self.images:
                self.images.move_to_end(key)
                c.create_image(x, y, image=self.images[key], anchor="nw")
        if not detailed:
            for city, lat, lon in JAPAN_CITIES:
                x, y = project(lat, lon)
                if (self.zoom < 7 and city == "京都") or (self.zoom < 5 and city in ("名古屋", "仙台")):
                    continue
                x, y = wrapped(x, self.center[0]) * size - left, y * size - top
                if 0 <= x < width and 0 <= y < height:
                    c.create_oval(x-3, y-3, x+3, y+3, fill="#506a7d", outline="#fff")
                    c.create_text(x+7, y, text=city, fill="#263e57", anchor="w",
                                  font=("Yu Gothic UI", 10, "bold"))
        for part in self.route:
            coords = [value for x, y in part for value in (wrapped(x, self.center[0]) * size - left, y * size - top)]
            if len(coords) >= 4:
                c.create_line(coords, fill="#fff", width=6, joinstyle="round", capstyle="round")
                c.create_line(coords, fill="#5361d0", width=3, joinstyle="round", capstyle="round")
            elif coords:
                x, y = coords
                c.create_oval(x-4, y-4, x+4, y+4, fill="#5361d0", outline="#fff", width=2)
        if self.marker:
            x, y = wrapped(self.marker[0], self.center[0]) * size - left, self.marker[1] * size - top
            c.create_polygon(x-7, y-13, x+7, y-13, x, y, fill="#1b58c8")
            c.create_oval(x-9, y-25, x+9, y-7, fill="#1b58c8", outline="white", width=2)
        mode = "道路地図" if detailed else "簡易地図 • Natural Earth"
        if self.pending and not detailed:
            mode += " · 道路地図を読み込み中"
        self.layer.set(f"{mode}   |   ズーム {self.zoom}")
