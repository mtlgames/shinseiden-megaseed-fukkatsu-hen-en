"""Labelled contact sheets of the pictures tools/gfx.py exported, packed in rows by their own size.

    python -X utf8 tools/gfx_sheet.py OUT_PREFIX GLOB [GLOB ...] [--scale 1.0] [--width 1600] [--height 1500]

GLOBs are relative to work/gfx/png. Writes OUT_PREFIX_01.png, _02.png ...
"""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw

PNG = Path(__file__).resolve().parents[1] / "work/gfx/png"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("globs", nargs="+")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--height", type=int, default=1500)
    a = ap.parse_args()
    files = [p for g in a.globs for p in sorted(PNG.glob(g))]
    pages, x, y, row = [Image.new("RGB", (a.width, a.height), (40, 40, 40))], 0, 0, 0
    for f in files:
        im = Image.open(f).convert("RGB")
        if a.scale != 1:
            size = (max(1, round(im.width * a.scale)), max(1, round(im.height * a.scale)))
            im = im.resize(size, Image.NEAREST if a.scale > 1 else Image.BILINEAR)
        label = f.stem.replace("_0_00", "")
        cell = max(im.width, 6 * len(label)) + 4
        if x + cell > a.width:
            x, y, row = 0, y + row, 0
        if y + im.height + 14 > a.height:
            pages.append(Image.new("RGB", (a.width, a.height), (40, 40, 40)))
            x, y, row = 0, 0, 0
        pages[-1].paste(im, (x, y + 11))
        ImageDraw.Draw(pages[-1]).text((x, y), label, fill=(255, 255, 0))
        x += cell
        row = max(row, im.height + 14)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    for n, page in enumerate(pages, 1):
        page.save("%s_%02d.png" % (a.out, n))
    print("%d pictures on %d sheets" % (len(files), len(pages)))


if __name__ == "__main__":
    main()
