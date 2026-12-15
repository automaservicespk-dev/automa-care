"""Draw a synthetic OCR fixture using the Windows graphics API."""
import ctypes as c
from ctypes import wintypes as w
import struct
import zlib


def make_png():
    class Header(c.Structure):
        _fields_ = [("size", w.DWORD), ("width", w.LONG), ("height", w.LONG),
                    ("planes", w.WORD), ("bits", w.WORD), ("compression", w.DWORD),
                    ("image_size", w.DWORD), ("xppm", w.LONG), ("yppm", w.LONG),
                    ("used", w.DWORD), ("important", w.DWORD)]
    gdi = c.WinDLL("gdi32", use_last_error=True)
    def bind(name, result, args):
        fn = getattr(gdi, name)
        fn.restype, fn.argtypes = result, args
        return fn
    ptr = c.c_void_p
    dc_create = bind("CreateCompatibleDC", ptr, [ptr])
    dib_create = bind("CreateDIBSection", ptr, [ptr, c.POINTER(Header), w.UINT, c.POINTER(ptr), ptr, w.DWORD])
    font_create = bind("CreateFontW", ptr, [c.c_int] * 13 + [w.LPCWSTR])
    select = bind("SelectObject", ptr, [ptr, ptr])
    text_out = bind("TextOutW", w.BOOL, [ptr, c.c_int, c.c_int, w.LPCWSTR, c.c_int])
    flush = bind("GdiFlush", w.BOOL, [])
    delete = bind("DeleteObject", w.BOOL, [ptr])
    dc_delete = bind("DeleteDC", w.BOOL, [ptr])
    width, height = 1200, 240
    dc = dc_create(None)
    header = Header(c.sizeof(Header), width, -height, 1, 32, 0, 0, 0, 0, 0, 0)
    bits = ptr()
    bitmap = dib_create(dc, c.byref(header), 0, c.byref(bits), None, 0)
    font = font_create(-44, 0, 0, 0, 700, 0, 0, 0, 1, 0, 0, 4, 0, "Arial")
    if not dc or not bitmap or not font or not bits.value:
        raise RuntimeError("Could not create synthetic graphics surface")
    old_bitmap, old_font = select(dc, bitmap), select(dc, font)
    try:
        c.memset(bits, 255, width * height * 4)
        for index, line in enumerate(("SYNTHETIC AUTOMA CARE", "Test: Example    Result: 42",
                                      "Units: example    Reference range: example")):
            if not text_out(dc, 20, 12 + index * 65, line, len(line)):
                raise RuntimeError("Could not draw fixture")
        flush()
        raw = c.string_at(bits, width * height * 4)
        scanlines = b"".join(b"\0" + raw[y*width*4:(y+1)*width*4:4] for y in range(height))
    finally:
        select(dc, old_font)
        select(dc, old_bitmap)
        delete(font)
        delete(bitmap)
        dc_delete(dc)
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(scanlines)) + chunk(b"IEND", b"")


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.output.open("xb") as output:
        output.write(make_png())
