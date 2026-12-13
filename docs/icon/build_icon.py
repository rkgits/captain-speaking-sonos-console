#!/usr/bin/env python3
"""
Build docs/icon/AppIcon.icns from docs/icon/captain-speaking.svg using only macOS tools.

    python3 docs/icon/build_icon.py

macOS draws no rounded mask for custom icons, so the SVG carries its own rounded corners and
needs a transparent background. Quick Look only renders SVG onto white, so the picture is
rendered twice (over white and over black) and the true transparency is recovered from the
difference. Then sips and iconutil make the .icns.
"""
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
SVG = os.path.join(HERE, "captain-speaking.svg")
OUT = os.path.join(HERE, "AppIcon.icns")


def render(svg_text, workdir, name):
    path = os.path.join(workdir, name + ".svg")
    open(path, "w").write(svg_text)
    subprocess.run(["qlmanage", "-t", "-s", "1024", "-o", workdir, path], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return read_png(path + ".png")


def read_png(path):
    d = open(path, "rb").read()
    i, idat, w, h, ctype = 8, b"", 0, 0, 0
    while i < len(d):
        n = struct.unpack(">I", d[i:i + 4])[0]
        kind = d[i + 4:i + 8]
        if kind == b"IHDR":
            w, h, depth, ctype = struct.unpack(">IIBB", d[i + 8:i + 18])
            assert depth == 8 and ctype in (2, 6), "unexpected PNG format"
        elif kind == b"IDAT":
            idat += d[i + 8:i + 8 + n]
        i += 12 + n
    bpp = 4 if ctype == 6 else 3
    raw = zlib.decompress(idat)
    stride = w * bpp
    rows, prev = [], bytearray(stride)
    pos = 0
    for _ in range(h):
        f = raw[pos]
        line = bytearray(raw[pos + 1:pos + 1 + stride])
        pos += 1 + stride
        if f == 1:
            for x in range(bpp, stride):
                line[x] = (line[x] + line[x - bpp]) & 255
        elif f == 2:
            for x in range(stride):
                line[x] = (line[x] + prev[x]) & 255
        elif f == 3:
            for x in range(stride):
                left = line[x - bpp] if x >= bpp else 0
                line[x] = (line[x] + ((left + prev[x]) >> 1)) & 255
        elif f == 4:
            for x in range(stride):
                a = line[x - bpp] if x >= bpp else 0
                b = prev[x]
                c = prev[x - bpp] if x >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                line[x] = (line[x] + pr) & 255
        rows.append(line)
        prev = line
    return w, h, bpp, rows


def write_png(path, w, h, rows):
    def chunk(kind, data):
        body = struct.pack(">I", len(data)) + kind + data
        return body + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + bytes(r) for r in rows)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    svg = open(SVG).read()
    head_end = svg.index(">", svg.index("<svg")) + 1
    work = tempfile.mkdtemp()
    try:
        def backed(color):
            return svg[:head_end] + f'<rect width="1024" height="1024" fill="{color}"/>' + svg[head_end:]
        w, h, bw, white = render(backed("#ffffff"), work, "on_white")
        _, _, bb, black = render(backed("#000000"), work, "on_black")
        out = []
        for y in range(h):
            rw, rb, row = white[y], black[y], bytearray(w * 4)
            for x in range(w):
                iw, ib = x * bw, x * bb
                diff = ((rw[iw] - rb[ib]) + (rw[iw + 1] - rb[ib + 1]) + (rw[iw + 2] - rb[ib + 2])) / 3.0
                a = 1.0 - diff / 255.0
                a = 0.0 if a < 0 else (1.0 if a > 1 else a)
                o = x * 4
                if a > 0.003:
                    row[o] = min(255, int(rb[ib] / a + 0.5))
                    row[o + 1] = min(255, int(rb[ib + 1] / a + 0.5))
                    row[o + 2] = min(255, int(rb[ib + 2] / a + 0.5))
                    row[o + 3] = int(a * 255 + 0.5)
            out.append(row)
        master = os.path.join(work, "master.png")
        write_png(master, w, h, out)
        iconset = os.path.join(work, "AppIcon.iconset")
        os.makedirs(iconset)
        for size in (16, 32, 128, 256, 512):
            for scale in (1, 2):
                px = size * scale
                name = f"icon_{size}x{size}{'@2x' if scale == 2 else ''}.png"
                subprocess.run(["sips", "-z", str(px), str(px), master, "--out", os.path.join(iconset, name)],
                               check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["iconutil", "-c", "icns", iconset, "-o", OUT], check=True)
        print("wrote", OUT, os.path.getsize(OUT), "bytes")
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
