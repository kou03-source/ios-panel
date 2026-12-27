# SPDX-License-Identifier: GPL-3.0-or-later
"""Build timed GPX tracks from geographical routes."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from itertools import chain, pairwise
from math import asin, atan2, ceil, cos, degrees, isfinite, radians, sin, sqrt
from pathlib import Path
from xml.parsers import expat


EARTH_RADIUS_M = 6_371_008.8
SPEED_PRESETS = {
    "ウォーキング": 4.5,
    "ジョギング": 8,
    "ランニング": 12,
    "自転車": 18,
    "車": 45,
}
RECORDED_SPEED = "GPXの記録時刻"
CUSTOM_SPEED = "速度を指定"


def checked_speed(kmh):
    try:
        speed = float(kmh)
    except (ValueError, TypeError):
        raise ValueError("速度を 0.1〜300 km/h の範囲で入力してください。") from None
    if not isfinite(speed) or not 0.1 <= speed <= 300:
        raise ValueError("速度を 0.1〜300 km/h の範囲で入力してください。")
    return speed


def speed_for_mode(mode, custom):
    if mode == CUSTOM_SPEED:
        return checked_speed(custom)
    if mode == RECORDED_SPEED:
        return None
    return SPEED_PRESETS[mode]


def distance_m(start, end):
    latitude1, latitude2 = radians(start[0]), radians(end[0])
    difference = radians(end[1] - start[1])
    value = sin((latitude2 - latitude1) / 2) ** 2 + cos(latitude1) * cos(latitude2) * sin(difference / 2) ** 2
    return 2 * EARTH_RADIUS_M * asin(sqrt(max(0.0, min(1.0, value))))


def route_distance(points):
    return sum(distance_m(start, end) for start, end in pairwise(points))


def read_gpx_segments(path):
    """Read the same GPX tracks and track points the replay command uses."""
    segments, hierarchy = [], []
    parser = expat.ParserCreate(namespace_separator="}")

    def reject_doctype(*_args):
        raise ValueError("DOCTYPE のあるGPXは読み込めません。")

    def start(tag, attrs):
        hierarchy.append(tag.rpartition("}")[2])
        if hierarchy == ["gpx", "trk", "trkseg"]:
            segments.append([])
        elif hierarchy == ["gpx", "trk", "trkseg", "trkpt"]:
            try:
                lat, lon = float(attrs["lat"]), float(attrs["lon"])
                if not (isfinite(lat) and isfinite(lon) and abs(lat) <= 90 and abs(lon) <= 180):
                    raise ValueError
            except (KeyError, ValueError):
                raise ValueError("GPXに緯度・経度が範囲外の点があります。") from None
            segments[-1].append((lat, lon))

    parser.StartDoctypeDeclHandler = reject_doctype
    parser.StartElementHandler = start
    parser.EndElementHandler = lambda _tag: hierarchy.pop()
    try:
        with Path(path).open("rb") as stream:
            parser.ParseFile(stream)
    except expat.ExpatError:
        raise ValueError("GPXファイルの形式を読み取れません。") from None
    segments = [segment for segment in segments if segment]
    if not segments:
        raise ValueError("再生用のトラックがGPXに見つかりません。")
    return segments


@dataclass(frozen=True)
class TrackPreview:
    segments: list
    point_count: int
    distance_m: float
    connected_distance_m: float


def read_gpx_preview(path):
    segments = read_gpx_segments(path)
    count = sum(map(len, segments))
    step = max(1, ceil(count / 12000))
    preview = [part[::step] + ([part[-1]] if (len(part) - 1) % step else []) for part in segments]
    distance = sum(route_distance(part) for part in segments)
    connectors = sum(distance_m(start[-1], end[0]) for start, end in pairwise(segments))
    return TrackPreview(preview, count, distance, distance + connectors)


def interpolate(start, end, meters):
    latitude, longitude = map(radians, start)
    next_latitude, next_longitude = map(radians, end)
    relative_longitude = next_longitude - longitude
    heading = atan2(sin(relative_longitude) * cos(next_latitude),
                    cos(latitude) * sin(next_latitude) - sin(latitude) * cos(next_latitude) * cos(relative_longitude))
    arc = meters / EARTH_RADIUS_M
    height = sin(latitude) * cos(arc) + cos(latitude) * sin(arc) * cos(heading)
    target_latitude = asin(max(-1, min(1, height)))
    target_longitude = longitude + atan2(sin(heading) * sin(arc) * cos(latitude),
                                         cos(arc) - sin(latitude) * sin(target_latitude))
    return degrees(target_latitude), (degrees(target_longitude) + 180) % 360 - 180


def timed_points(points, kmh):
    """Sample the whole polyline at regular intervals and include its exact endpoint."""
    rate = checked_speed(kmh) / 3.6
    route = [(start, end, distance_m(start, end)) for start, end in pairwise(points)]
    distance = sum(leg[2] for leg in route)
    if distance < 0.001:
        raise ValueError("移動ルートには異なる地点を2か所以上指定してください。")
    duration = distance / rate
    # Keep ordinary trips close to one fix per second and bound the generated track for long trips.
    intervals = max(1, min(50000, ceil(duration)))
    yield 0, route[0][0]
    leg_start = 0.0
    index = 0
    for sample in range(1, intervals):
        target = distance * sample / intervals
        while target > leg_start + route[index][2]:
            leg_start += route[index][2]
            index += 1
        start, end, _ = route[index]
        yield target / rate, interpolate(start, end, target - leg_start)
    yield duration, route[-1][1]


def prepare_timed_gpx(spec, destination):
    if "filename" in spec:
        points = chain.from_iterable(read_gpx_segments(spec["filename"]))
    else:
        points = spec["points"]
    epoch = datetime(2000, 1, 1, tzinfo=timezone.utc)
    with destination.open("w", encoding="utf-8") as output:
        output.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                     '<gpx version="1.1" creator="iOS Panel" xmlns="http://www.topografix.com/GPX/1/1">'
                     '<trk><trkseg>\n')
        for seconds, (latitude, longitude) in timed_points(points, spec["speed_kmh"]):
            timestamp = (epoch + timedelta(seconds=seconds)).isoformat(timespec="milliseconds")
            output.write(f'  <trkpt lat="{latitude:.8f}" lon="{longitude:.8f}"><time>{timestamp}</time></trkpt>\n')
        output.write("</trkseg></trk></gpx>\n")
