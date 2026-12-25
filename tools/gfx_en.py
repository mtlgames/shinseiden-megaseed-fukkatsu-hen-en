"""Draw the English pictures from gfx/text.tsv and put them into the game's files (used by tools/build.py).

    python -X utf8 tools/gfx_en.py            # check every row, write work/gfx/en/*.png: each original above its English
    python -X utf8 tools/gfx_en.py PART ...   # only the files whose path holds PART

files() returns {disc path: bytes}. Rows of gfx/text.tsv: file, part, style, English, Japanese.
  part   offset of the CHAR picture in the file (hex), "#6": the LZSS block that holds it, counted from 0, or "tim"
  style  one entry of STYLES. English "@NAME" is that name in docs/speakers.tsv; " | " parts two lines.
Formats: docs/re/graphics.md. Fonts: docs/fonts.md.
"""
import struct
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import font
import gfx
import lzss
import story

TEXT = ROOT / "gfx/text.tsv"
TREE = ROOT / "work/disc/tree"
SERIF = ROOT / "fonts/LiberationSerif-Bold.ttf"
OVER = 8    # the big letters are drawn this much larger, then shrunk

# clear: the box the Japanese stands in (x0, y0, x1, y1), emptied first; centre: of the English; size: of the letters
CARD = {"clear": (0, 118, 256, 168), "centre": (128, 139), "size": 23, "width": 244, "edge": 1}
STYLES = {
    "card": CARD,
    "preview": {**CARD, "clear": (0, 90, 256, 140), "centre": (128, 116)},
    "next": {"clear": (0, 84, 256, 156), "centre": (128, 120),"size": 44, "width": 240, "edge": 0, "flat": True,
             "font": ROOT / "fonts/LiberationSerif-Regular.ttf"},
    "end": {"clear": (0, 0, 60, 55), "centre": (30, 28), "size": 30, "width": 58, "edge": 0},
}
# The name tags of the level-up screen: ink and shadow colours, the columns a name may stand in, first row of each tag
TAG_ROWS = (17, 33, 49, 65)
TAG = {"ink": 15, "shadow": 14, "left": 219, "right": 255}
# "Sunrise" on the title pictures: the clean rock to copy lies `rock` pixels away, `at` is where the letters stand
CREDIT = {
    "credit": {"clear": (106, 204, 168, 218), "rock": (66, 0), "at": (109, 216), "size": 12, "gap": 0.5,
               "font": ROOT / "fonts/LiberationSans-Regular.ttf"},
    "credit0": {"clear": (40, 220, 104, 236), "rock": (0, -17), "at": (42, 232), "size": 12, "gap": 1, "font": SERIF},
}


def rows():
    out = []
    for line in TEXT.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            path, part, style, en, jp = line.split("\t")
            out.append((path, part, style, story.speakers()[en[1:]] if en.startswith("@") else en, jp))
    return out


# ---- letters

def big(text, size, width, edge, path=SERIF):
    """(coverage of the letters, coverage of their outline) as 0..1 arrays, at the game's own pixels."""
    lines = text.split(" | ")
    face = ImageFont.truetype(str(path), size * OVER)
    while max(face.getlength(t) for t in lines) > (width - 2 * edge) * OVER:
        size -= 1
        face = ImageFont.truetype(str(path), size * OVER)
    if size < 12:
        raise SystemExit(f"{text!r}: {size} px letters are too small to read, use two lines")
    step = round(size * 0.95)
    high = step * (len(lines) - 1) + round(size * 1.4)
    img = Image.new("L", (width * OVER, high * OVER))
    draw = ImageDraw.Draw(img)
    for k, line in enumerate(lines):
        draw.text((width * OVER // 2, (k * step + size) * OVER), line, 255, face, anchor="ms")
    ink = np.asarray(img.resize((width, high), Image.BOX), np.float32) / 255
    used = np.nonzero(ink.max(1))[0]
    ink = np.pad(ink[used[0]:used[-1] + 1], edge)
    around = np.zeros_like(ink)
    for dy in range(-edge, edge + 1):
        for dx in range(-edge, edge + 1):
            around = np.maximum(around, np.roll(ink, (dy, dx), (0, 1)))
    return ink, around


@lru_cache(None)
def small_font():
    return font.font(font.FONT.read_bytes()), font.spans()


def small(text):
    """The game's own letters as a 0/1 array, 11 rows, with their own widths."""
    data, spans = small_font()
    out = np.zeros((font.ROWS, sum(spans[ord(c)][1] for c in text) - 1), np.uint8)
    x = 0
    for c in text:
        first, step = spans[ord(c)]
        if c != " ":
            for y, row in enumerate(font.glyph(data, ord(c))):
                for col in range(first, 8):
                    if row & 0x80 >> col and x + col - first < out.shape[1]:
                        out[y, x + col - first] = 1
        x += step
    return out


def shadowed(bits, edge=1):
    """0 nothing, 1 outline, 2 letter; grown by the outline on every side."""
    ink = np.pad(bits, edge)
    around = np.zeros_like(ink)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            around |= np.roll(ink, (dy, dx), (0, 1))
    return around + ink


# ---- pictures as palette numbers

class Char:
    """One frame of a CHAR picture: self.px holds palette numbers, pack() the file bytes with px in them."""

    def __init__(self, data):
        self.data = bytes(data)
        self.w, self.h, frames, flags = struct.unpack_from("<HHBB", data, 8)
        if data[:4] != b"CHAR" or frames != 1:
            raise SystemExit("not a CHAR picture of one frame")
        self.clut, self.at = struct.unpack_from("<II", data, 0x18)
        self.deep = flags & 1
        self.packed = data[self.at + 8:self.at + 12] == lzss.MAGIC
        body = lzss.decode(data[self.at + 8:])[0] if self.packed else data[self.at + 8:]
        raw = np.frombuffer(body, np.uint8)
        if not self.deep:
            raw = np.stack([raw & 15, raw >> 4], 1).reshape(-1)
        self.stride = self.w if self.deep else (self.w + 1) // 2 * 2
        self.rest = b"" if self.packed else body[self.stride * self.h // (1 if self.deep else 2):]
        self.px = raw[:self.stride * self.h].reshape(self.h, self.stride).copy()
        size = min(256 if self.deep else 16, (self.at - self.clut) // 2)
        self.pal = np.frombuffer(data, "<u2", size, self.clut)

    def pack(self):
        px = self.px if self.deep else self.px[:, ::2] | self.px[:, 1::2] << 4
        body = px.astype(np.uint8).tobytes()
        head = bytearray(self.data[:self.at + 8])
        struct.pack_into("<HH", head, 8, self.w, self.h)
        return bytes(head) + (lzss.encode(body) if self.packed else body + self.rest)

    def image(self):
        table = np.zeros((256, 3), np.uint8)
        table[:len(self.pal)] = gfx.rgb(self.pal.tobytes())
        return Image.fromarray(table[self.px][:, :self.w], "RGB")

    def nearest(self, want, used=None):
        """Palette number of the opaque colour nearest to each grey or (r, g, b) of `want`."""
        table = gfx.rgb(self.pal.tobytes()).astype(np.int32)
        ok = [k for k in range(len(self.pal)) if self.pal[k] and (used is None or k in used)]
        diff = np.abs(table[ok][None] - np.asarray(want, np.int32).reshape(-1, 1 if np.ndim(want) < 2 else 3)[:, None])
        return np.array(ok)[diff.sum(2).argmin(1)]

    def clear_colour(self):
        """Palette number of the picture's empty ground: its most common one."""
        return np.bincount(self.px.ravel()).argmax()


def draw_big(pic, en, style):
    s = STYLES[style]
    x0, y0, x1, y1 = s["clear"]
    old = pic.px[y0:y1, x0:x1].copy()
    ground = pic.clear_colour()
    if (pic.px[y0, x0:x1] != ground).any() or (pic.px[y1 - 1, x0:x1] != ground).any():
        raise SystemExit(f"{en!r}: something crosses the edge of the cleared box")
    pic.px[y0:y1, x0:x1] = ground
    ink, around = big(en, s["size"], s["width"], s["edge"], s.get("font", SERIF))
    h, w = ink.shape
    top, left = s["centre"][1] - h // 2, s["centre"][0] - w // 2
    if top < y0 or top + h > y1 or left < 0 or left + w > pic.w:
        raise SystemExit(f"{en!r}: {w}x{h} does not fit the {style} box")
    used = set(np.unique(old)) - {ground}
    if style == "end":      # black ground, no see-through pixels: every grey is a colour of the palette
        greys = np.arange(256)
        table = pic.nearest(greys, used | {0})
        table[0] = ground
        shown = ink > 0
        value = table[(ink * 255).astype(int)]
    elif "flat" in s:
        shown = ink >= 0.5
        value = np.full(ink.shape, np.bincount(old[old != ground]).argmax())
    else:
        table = pic.nearest(np.arange(256), used)
        shown = around >= 0.45
        value = table[(ink * 255).astype(int)]
    area = pic.px[top:top + h, left:left + w]
    area[shown] = value[shown]


def draw_roll(pic, en):
    """A line of the staff roll: the picture takes the width of its text (the game centres it by that width)."""
    titled = en.startswith("[")
    art = shadowed(small(en))
    if titled or art.shape[0] > pic.h:
        art = np.pad(art, ((max(0, pic.h - art.shape[0]) // 2, 0), (0, 0)))
    ground = 0
    white, black = pic.nearest([255, 0])
    w = (art.shape[1] + 7) // 8 * 8 if titled else (art.shape[1] + 3) // 4 * 4
    pic.w = pic.stride = w
    pic.h = max(pic.h, art.shape[0])
    pic.px = np.full((pic.h, w), ground, np.uint8)
    left = (w - art.shape[1]) // 2
    area = pic.px[:art.shape[0], left:left + art.shape[1]]
    area[art == 1], area[art == 2] = black, white
    pic.rest = b""


def draw_tags(pic, names):
    """The four name tags of the level-up screen: the Japanese is wiped with the tag's own ground, column by column."""
    old, letters = pic.px.copy(), (TAG["ink"], TAG["shadow"])
    for top in TAG_ROWS:
        for dy in range(15):
            for x in range(TAG["left"], pic.w):
                if old[top + dy, x] in letters:
                    # the same spot of a tag whose name doesn't cover it, else the nearest clear one in the row
                    near = [old[t + dy, x] for t in TAG_ROWS]
                    near += [old[t + dy, k] for d in range(1, pic.w) for k in (x + d, x - d) if k < pic.w
                             for t in TAG_ROWS if d < 12]
                    pic.px[top + dy, x] = next(v for v in near if v not in letters)
    for top, name in zip(TAG_ROWS, names, strict=True):
        bits = small(name)
        left = (TAG["left"] + TAG["right"] - bits.shape[1]) // 2
        if left < TAG["left"]:
            raise SystemExit(f"{name!r} is too long for its tag")
        for dy, dx, colour in ((1, 1, TAG["shadow"]), (0, 0, TAG["ink"])):
            for y, x in zip(*np.nonzero(bits)):
                pic.px[top + 1 + y + dy, left + x + dx] = colour


# ---- files

def tim_credit(data, style, en):
    """The company's name on the title pictures (15-bit colour): clean rock over the Japanese, then white letters."""
    s = CREDIT[style]
    x0, y0, x1, y1 = s["clear"]
    w, h = struct.unpack_from("<HH", data, 16)
    px = np.frombuffer(data, "<u2", w * h, 20).reshape(h, w).copy()
    dx, dy = s["rock"]
    px[y0:y1, x0:x1] = px[y0 + dy:y1 + dy, x0 + dx:x1 + dx].copy()
    face = ImageFont.truetype(str(s["font"]), s["size"] * OVER)
    img = Image.new("L", (w * OVER, h * OVER))
    x = s["at"][0] * OVER
    for c in en:
        ImageDraw.Draw(img).text((x, s["at"][1] * OVER), c, 255, face, anchor="ls")
        x += face.getlength(c) + s["gap"] * OVER
    if x / OVER > x1 + s["gap"]:
        raise SystemExit(f"{en!r} is wider than the name it replaces")
    ink = np.minimum(1, np.asarray(img.resize((w, h), Image.BOX), np.float32)[..., None] / 255 * 1.4)
    old = np.stack([px & 31, px >> 5 & 31, px >> 10 & 31], 2)
    new = np.rint(old * (1 - ink) + 31 * ink).astype(np.uint16)
    done = new[..., 0] | new[..., 1] << 5 | new[..., 2] << 10 | px & 0x8000
    return bytes(data[:20]) + np.where(ink[..., 0] > 0, done, px).astype("<u2").tobytes() + bytes(data[20 + 2 * w * h:])


def change(data, items):
    """The file with its rows drawn in; items = [(part, style, English)]."""
    data = bytearray(data)
    if items[0][1] == "roll":
        return roll(bytes(data), {int(p, 16): en for p, _, en in items})
    for part, style, en in items:
        if part == "tim":
            data = bytearray(tim_credit(data, style, en))
            continue
        at = list(lzss.blocks(bytes(data)))[int(part[1:])][0] if part[0] == "#" else int(part, 16)
        if data[at:at + 4] != lzss.MAGIC:
            pic = Char(data[at:])
            draw(pic, style, en)
            if at:
                raise SystemExit("a plain picture has to be the whole file")
            data = bytearray(pic.pack())
            continue
        raw, used = lzss.decode(data[at:])
        p = raw.find(b"CHAR")
        pic = Char(raw[p:])
        draw(pic, style, en)
        new = lzss.encode(raw[:p] + pic.pack())
        # parts start at 0x24 + a multiple of 0x200: the next one's place is the room this one has
        room = (used + 0x1FF) // 0x200 * 0x200
        if len(new) > room:
            raise SystemExit(f"{en!r}: {len(new)} bytes, the part has {room}")
        data[at:at + room] = new + bytes(data[at + len(new):at + room] if len(new) >= used else
                                         bytes(used - len(new)) + data[at + used:at + room])
    return bytes(data)


def draw(pic, style, en):
    draw_tags(pic, en.split(" | ")) if style == "tags" else draw_big(pic, en, style)


def roll(data, texts):
    """SYS/ROLL.DAT: a table of offsets, then one CHAR per line."""
    first = data.find(b"CHAR")
    table = struct.unpack_from(f"<{first // 4}I", data)
    ends = [*table[1:], len(data)]
    out, places = bytearray(first), []
    for at, end in zip(table, ends):
        piece = data[at:end]
        if at in texts:
            pic = Char(piece)
            draw_roll(pic, texts[at])
            piece = pic.pack()
        places.append(len(out))
        out += piece + bytes(-len(piece) % 4)
    struct.pack_into(f"<{len(places)}I", out, 0, *places)
    return bytes(out)


def files(want=()):
    by_file = {}
    for path, part, style, en, _ in rows():
        if not want or any(w.upper() in path.upper() for w in want):
            by_file.setdefault(path, []).append((part, style, en))
    return {path: change((TREE / path).read_bytes(), items) for path, items in by_file.items()}


def pictures(data):
    """Every picture of a file, for the comparison sheet."""
    if data[:4] == b"\x10\0\0\0":
        return [gfx.tim(data)]
    out, p = [], 0
    spans = list(lzss.blocks(data)) if data[:4] == b"MEGA" else []
    for _, raw, _ in spans:
        if (q := raw.find(b"CHAR")) >= 0:
            out += gfx.char(raw, q)
    if spans:
        return out
    while (p := data.find(b"CHAR", p)) >= 0:
        out += gfx.char(data, p)
        p += 4
    return out


def main():
    want = sys.argv[1:]
    out = ROOT / "work/gfx/en"
    out.mkdir(parents=True, exist_ok=True)
    made = files(want)
    for path, new in made.items():
        old = (TREE / path).read_bytes()
        pairs = [(a, b) for a, b in zip(pictures(old), pictures(new), strict=True) if a.tobytes() != b.tobytes()]
        wide = max(max(a.width, b.width) for a, b in pairs) + 8
        cols = max(1, 1100 // (2 * wide))
        high = max(max(a.height, b.height) for a, b in pairs) + 4
        sheet = Image.new("RGB", (cols * 2 * wide, -(-len(pairs) // cols) * high), (70, 70, 110))
        for n, (a, b) in enumerate(pairs):
            x, y = n % cols * 2 * wide, n // cols * high
            sheet.paste(a, (x, y))
            sheet.paste(b, (x + wide, y))
        sheet.save(out / (Path(path).stem + ".png"))
    print(f"{len(made)} files redrawn, comparisons in {out.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
