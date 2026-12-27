# SPDX-License-Identifier: GPL-3.0-or-later
"""Windows browser video for the pinned pymobiledevice3 screen server."""

import asyncio
import base64
import json
import logging
from functools import lru_cache
from pathlib import Path

import av
from pymobiledevice3.remote.core_device.screen_stream import (
    ScreenStreamServer,
    hevc_decoder_configuration_record,
)


logger = logging.getLogger(__name__)
JPEG_REQUEST = [b"GET", b"/stream.bin?ios-panel-video=jpeg"]
MAX_EDGE = 1440


class JpegEncoder:
    """Decode the upstream length-prefixed HEVC units in order, then encode JPEG."""

    def __init__(self):
        self.description = b""
        self.decoder = None
        self.encoder = None

    def convert(self, message, description):
        kind, data = message[4], message[5:]
        if kind == 3:
            self.description = base64.b64decode(json.loads(data)["description"])
            self.decoder = None
        if kind > 2:
            return message
        if kind == 2 or (kind == 0 and self.decoder is None):
            self.description = description or self.description
            self.decoder = av.CodecContext.create("hevc", "r")
            self.decoder.extradata = self.description
            self.decoder.thread_count = 4
            self.decoder.thread_type = "SLICE"
        if self.decoder is None:
            return b""
        frames = self.decoder.decode(av.Packet(data))
        if not frames:
            raise ValueError("No decoded frame from an HEVC access unit")
        frame = frames[-1]
        if frame.is_corrupt:
            raise ValueError("Incomplete decoded frame")

        scale = min(1, MAX_EDGE / max(frame.width, frame.height))
        width = max(2, round(frame.width * scale / 2) * 2)
        height = max(2, round(frame.height * scale / 2) * 2)
        if self.encoder is None or (self.encoder.width, self.encoder.height) != (width, height):
            self.encoder = av.CodecContext.create("mjpeg", "w")
            self.encoder.width, self.encoder.height = width, height
            self.encoder.pix_fmt = "yuvj420p"
            self.encoder.options = {"qmin": "4", "qmax": "8"}
        resized = frame.reformat(width=width, height=height, format="yuvj420p", interpolation="BILINEAR")
        resized.pts = None
        jpeg = b"".join(bytes(packet) for packet in self.encoder.encode(resized))
        return (len(jpeg) + 1).to_bytes(4, "big") + bytes([kind]) + jpeg if jpeg else b""


class VideoWriter:
    """Convert only video chunks while the upstream server handles HTTP and controls."""

    def __init__(self, writer, server):
        self.writer = writer
        self.server = server
        self.encoder = None
        self.chunked = False
        self.pending = None

    def write(self, data):
        if self.chunked:
            self.pending = data
        else:
            self.chunked = self.encoder is not None and b"Transfer-Encoding: chunked\r\n" in data
            self.writer.write(data)

    async def drain(self):
        if self.pending is not None:
            # pymobiledevice3 11.65 writes one framed message per HTTP chunk.
            message = self.pending.split(b"\r\n", 1)[1][:-2]
            self.pending = None
            kind = message[4]
            if kind == 1 and self.encoder.decoder is None:
                self.server._request_recovery_idr(reason="compatible-video-decode")
                return
            description = b""
            try:
                if kind == 2 or (kind == 0 and self.encoder.decoder is None):
                    parameters = (self.server._vps_nal, self.server._sps_nal, self.server._pps_nal)
                    if all(parameters):
                        description = hevc_decoder_configuration_record(*parameters)
                message = await asyncio.to_thread(self.encoder.convert, message, description)
            except (av.FFmpegError, ValueError) as error:
                logger.debug("Compatible video frame skipped: %s", error)
                self.encoder.decoder = None
                self.server._request_recovery_idr(reason="compatible-video-decode")
                return
            if message:
                self.writer.write(f"{len(message):x}\r\n".encode() + message + b"\r\n")
        await self.writer.drain()

    def close(self):
        self.writer.close()


class RequestReader:
    def __init__(self, reader, writer):
        self.reader = reader
        self.writer = writer
        self.reading_request_line = True

    async def readline(self):
        line = await self.reader.readline()
        if self.reading_request_line and line.split()[:2] == JPEG_REQUEST:
            self.writer.encoder = JpegEncoder()
        self.reading_request_line = line == b"\r\n"
        return line

    async def readexactly(self, size):
        return await self.reader.readexactly(size)


@lru_cache(maxsize=4)
def compatible_viewer(script):
    supplement = Path(__file__).with_name("mirror_video.js").read_bytes()
    start = b"async function run() {\n"
    canvas = b"const ctx = canvas.getContext('2d');"
    draw = b"        drawFrame(f);\n"
    substitutions = (
        (start, supplement + b"\n" + start + b"    const {VideoDecoder, StreamChunk} = videoBackend;\n"),
        (b"new EncodedVideoChunk(", b"new StreamChunk("),
        (b"fetch('/stream.bin',", b"fetch(videoStreamUrl,"),
        (b"            frameCount++;\n", b""),
        (draw, draw + b"        frameCount++;\n"),
        (canvas, b"const ctx = new URLSearchParams(location.search).get('video') === 'hevc'\n"
         b"    ? canvas.getContext('2d') : canvas.getContext('2d', {willReadFrequently: true});"),
    )
    for original, replacement in substitutions:
        if script.count(original) != 1:
            raise RuntimeError("Unexpected pymobiledevice3 viewer layout")
        script = script.replace(original, replacement)
    return script


class CompatibleScreenServer(ScreenStreamServer):
    async def _serve_connection(self, reader, writer):
        video_writer = VideoWriter(writer, self)
        await super()._serve_connection(RequestReader(reader, video_writer), video_writer)

    @staticmethod
    def _send_static(writer, body, content_type):
        if content_type == b"application/javascript; charset=utf-8":
            body = compatible_viewer(body)
        ScreenStreamServer._send_static(writer, body, content_type)


def install_compatible_mirror():
    from pymobiledevice3.cli.developer import core_device

    core_device.ScreenStreamServer = CompatibleScreenServer
