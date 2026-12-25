"""Export the game's pictures to PNG for the graphics-text survey. Format notes: docs/re/graphics.md.

    python -X utf8 tools/gfx.py [NAME-PART ...]    # writes work/gfx/png/**; no argument: every picture file

Handles CHAR pictures (plain, or inside LZSS blocks and .ANI/.ENE files) and .TIM files.
"""
import os
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import lzss

DATA = ROOT / "work/disc/tree/DATA"
OUT = ROOT / "work/gfx/png"
KINDS = {".CHR", ".ANI", ".ENE", ".TIM", ".BIN", ".DAT"}


def rgb(raw):
    c = np.frombuffer(raw, "<u2").astype(np.uint32)
    rows = np.stack([(c & 31) << 3, (c >> 5 & 31) << 3, (c >> 10 & 31) << 3], 1).astype(np.uint8)
    rows[c == 0] = (255, 0, 255)  # transparent
    return rows


def paint(pixels, clut, width, height, deep):
    raw = np.frombuffer(pixels, np.uint8)
    if not deep:
        raw = np.stack([raw & 15, raw >> 4], 1).reshape(-1)
        width_px = (width + 1) // 2 * 2
    else:
        width_px = width
    need = width_px * height
    if len(raw) < need or not need:
        return None
    pal = np.zeros((256, 3), np.uint8)
    pal[:len(clut)] = clut[:256]
    return Image.fromarray(pal[raw[:need].reshape(height, width_px)][:, :width], "RGB")


def char(data, at=0):
    """The frames of one CHAR picture; none if the header does not describe one."""
    w, h, frames, deep = struct.unpack_from("<HHBB", data, at + 8)
    if not (0 < w <= 1024 and 0 < h <= 1024 and frames and at + 0x1C + 4 * frames <= len(data)):
        return
    clut, *starts = struct.unpack_from("<%dI" % (frames + 1), data, at + 0x18)
    if not 0x1C + 4 * frames <= clut < min(starts) or at + max(starts) >= len(data):
        return
    colours = rgb(data[at + clut:at + min(min(starts), clut + 512)])
    for start in starts:
        body = data[at + start + 8:]  # each frame: u32 packed flag, u32 0, then the pixels
        if body[:4] == lzss.MAGIC:
            body = lzss.decode(body)[0]
        yield paint(body, colours, w, h, deep & 1)


def tim(data):
    flags = struct.unpack_from("<I", data, 4)[0]
    p, colours = 8, None
    if flags & 8:
        size, _, _, cw, _ = struct.unpack_from("<IHHHH", data, p)
        colours = rgb(data[p + 12:p + 12 + cw * 2])
        p += size
    _, _, _, w, h = struct.unpack_from("<IHHHH", data, p)
    body = data[p + 12:]
    if flags & 7 == 2:
        return Image.fromarray(rgb(body[:w * h * 2]).reshape(h, w, 3), "RGB")
    deep = flags & 7 == 1
    return paint(body, colours, w * (2 if deep else 4), h, deep)


def export(path):
    data, made = path.read_bytes(), 0
    base = OUT / path.relative_to(DATA).with_suffix("")
    base.parent.mkdir(parents=True, exist_ok=True)

    def save(img, tag):
        nonlocal made
        if img:
            img.save(str(base) + tag + ".png")
            made += 1

    if data[:4] == b"\x10\0\0\0":
        save(tim(data), "")
        return path.name, made
    spans = list(lzss.blocks(data))
    for at, raw, _ in spans:
        p = raw.find(b"CHAR")
        while p >= 0:
            if p + 0x20 < len(raw):
                for k, img in enumerate(char(raw, p)):
                    save(img, "_z%05x_%x_%02d" % (at, p, k))
            p = raw.find(b"CHAR", p + 4)
    p = data.find(b"CHAR")
    while p >= 0:
        if p + 0x20 < len(data) and not any(at <= p < at + used for at, _, used in spans):
            for k, img in enumerate(char(data, p)):
                save(img, "_%05x_%02d" % (p, k))
        p = data.find(b"CHAR", p + 4)
    return path.name, made


def main():
    want = [a.upper() for a in sys.argv[1:]]
    files = [p for p in DATA.rglob("*") if p.suffix in KINDS and (not want or any(w in p.as_posix() for w in want))]
    with ProcessPoolExecutor(max(1, min(8, (os.cpu_count() or 2) - 2))) as pool:
        done = list(pool.map(export, files, chunksize=4))
    print("%d pictures from %d files -> %s" % (sum(n for _, n in done), len(done), OUT.relative_to(ROOT)))
    print("no picture:", " ".join(n for n, k in done if not k) or "-")


if __name__ == "__main__":
    main()
