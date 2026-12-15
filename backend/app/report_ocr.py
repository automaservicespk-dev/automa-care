"""Opt-in, ephemeral OCR for bounded synthetic PNG fixtures."""
from pathlib import Path
import os
import struct
import subprocess
from threading import BoundedSemaphore
import zlib


MAX_BYTES = 1024 * 1024
MAX_PIXELS = 2_000_000
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class InvalidImage(ValueError):
    pass


class OcrBusy(Exception):
    pass


class OcrUnavailable(Exception):
    pass


def validate_png(data: bytes) -> None:
    if len(data) > MAX_BYTES or not data.startswith(PNG_SIGNATURE):
        raise InvalidImage()
    pos, header, compressed, ended = 8, None, bytearray(), False
    chunks, metadata = 0, set()
    while pos < len(data):
        chunks += 1
        if chunks > 128 or pos + 12 > len(data):
            raise InvalidImage()
        size = struct.unpack_from(">I", data, pos)[0]
        kind = data[pos + 4:pos + 8]
        end = pos + 12 + size
        if end > len(data):
            raise InvalidImage()
        payload = data[pos + 8:pos + 8 + size]
        crc = struct.unpack_from(">I", data, pos + 8 + size)[0]
        if zlib.crc32(kind + payload) & 0xffffffff != crc:
            raise InvalidImage()
        if kind == b"IHDR":
            if header is not None or pos != 8 or size != 13:
                raise InvalidImage()
            width, height, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", payload)
            if (not width or not height or width * height > MAX_PIXELS or max(width, height) > 4096
                    or depth != 8 or color not in (0, 2, 6) or compression or filtering or interlace):
                raise InvalidImage()
            header = (width, height, {0: 1, 2: 3, 6: 4}[color])
        elif kind == b"IDAT":
            if header is None:
                raise InvalidImage()
            compressed.extend(payload)
        elif kind == b"sBIT":
            if (header is None or compressed or kind in metadata or size != header[2]
                    or any(value < 1 or value > 8 for value in payload)):
                raise InvalidImage()
            metadata.add(kind)
        elif kind in (b"pHYs", b"sRGB", b"gAMA", b"cHRM"):
            sizes = {b"pHYs": 9, b"sRGB": 1, b"gAMA": 4, b"cHRM": 32}
            if header is None or compressed or size != sizes[kind] or kind in metadata:
                raise InvalidImage()
            metadata.add(kind)
        elif kind == b"IEND":
            if size or not compressed or end != len(data):
                raise InvalidImage()
            ended = True
        else:
            raise InvalidImage()
        pos = end
        if ended:
            break
    if not header or not ended:
        raise InvalidImage()
    width, height, channels = header
    stride = width * channels + 1
    expected = stride * height
    try:
        decoder = zlib.decompressobj()
        pixels = decoder.decompress(compressed, expected + 1)
    except zlib.error:
        raise InvalidImage() from None
    if (len(pixels) != expected or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail
            or any(pixels[i] > 4 for i in range(0, expected, stride))):
        raise InvalidImage()


def explain_structure(text: str) -> list[str]:
    labels = (("reference range", "A reference range is a comparison interval printed by the laboratory."),
              ("units", "Units describe how a result is measured."),
              ("result", "A result is the value or observation printed for a test."),
              ("test", "The test label identifies what the report is describing."))
    lower = text.lower()
    return [explanation for label, explanation in labels if label in lower]


class TesseractOcr:
    def __init__(self, executable: Path):
        if not executable.is_absolute() or not executable.is_file():
            raise ValueError("OCR requires an absolute path to the trusted Tesseract executable")
        self.executable = executable
        self._slot = BoundedSemaphore(1)

    def scan(self, data: bytes) -> dict:
        if not self._slot.acquire(blocking=False):
            raise OcrBusy()
        try:
            validate_png(data)
            try:
                result = subprocess.run(
                    [str(self.executable), "stdin", "stdout", "-l", "eng", "--psm", "6"],
                    input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0,
                    check=True,
                )
            except (OSError, subprocess.SubprocessError):
                raise OcrUnavailable() from None
            text = result.stdout.decode("utf-8", errors="replace").strip()
            if len(text) > 4000 or "SYNTHETIC AUTOMA CARE" not in " ".join(text.upper().split()):
                raise InvalidImage()
            return {"text": text, "explanations": explain_structure(text),
                    "notice": "Synthetic extraction only. A qualified clinician must interpret medical results."}
        finally:
            self._slot.release()
