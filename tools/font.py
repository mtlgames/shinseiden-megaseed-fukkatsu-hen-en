"""The English font: the game's own 6x11 letters (DATA/SYS/FONTS.BIN) with a pixel width for each, and a few redrawn ones.

    python -X utf8 tools/font.py     # print the width table

widths() is what the program's new text engine reads (asm/engine.asm, Widths) and what tools/entext.py measures with,
so the build and the game always agree. Glyph changes: docs/fonts.md.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "work/disc/tree/DATA/SYS/FONTS.BIN"
DISC_PATH = "DATA/SYS/FONTS.BIN"
ROWS = 11
FIRST, LAST = 0x20, 0x7F
SPACE = 3
CELL = 6    # a letter in fixed mode
WIDE = 12   # a two-byte character

# Redrawn letters, 11 rows. 5C was a yen sign and 7E an overline: neither is wanted in English.
REDRAWN = {
    0x22: ["#..#", "#..#", "#..#", "", "", "", "", "", "", "", ""],                        # " (straight quotes, was slanted closing quote)
    0x2E: ["", "", "", "", "", "", "", "", "", "##", ""],                              # . (was one pixel)
    0x3A: ["", "", "", "", "", "..##", "", "", "..##", "", ""],                        # : (was rows 2 and 7, high above lowercase)
    0x5C: ["", "", "", "", "", "#######", "", "", "", "", ""],                         # em dash
}
# Digits all move the cursor by the same amount, so numbers don't jitter ("4" is wider than the rest).
DIGIT_FIRST, DIGIT_WIDTH = 1, 5


def glyph(data, code):
    at = (code - 0x21) * ROWS
    return data[at:at + ROWS]


def font(data):
    """FONTS.BIN with the redrawn letters."""
    out = bytearray(data)
    for code, art in REDRAWN.items():
        rows = bytes(int(r.ljust(8, ".").replace(".", "0").replace("#", "1"), 2) for r in art)
        assert len(rows) == ROWS
        out[(code - 0x21) * ROWS:(code - 0x20) * ROWS] = rows
    return bytes(out)


def spans(data=None):
    """{code: (first pixel column, pixels to move the cursor)} for proportional text."""
    data = font(FONT.read_bytes()) if data is None else data
    out = {0x20: (0, SPACE)}
    for code in range(0x21, LAST + 1):
        ink = 0
        for row in glyph(data, code):
            ink |= row
        cols = [c for c in range(8) if ink & 0x80 >> c]
        out[code] = (cols[0], cols[-1] - cols[0] + 2) if cols else (0, SPACE)
    for code in range(0x30, 0x3A):
        if out[code][0] >= DIGIT_FIRST:
            out[code] = (DIGIT_FIRST, DIGIT_WIDTH)
    return out


def table():
    """The engine's bytes: first column << 4 | width, from code 20."""
    s = spans()
    assert all(first < 8 and 0 < width < 16 and first + width <= WIDE for first, width in s.values())
    return bytes(s[c][0] << 4 | s[c][1] for c in range(FIRST, LAST + 1))


if __name__ == "__main__":
    print(" ".join(f"{chr(c)}={w}" for c, (_, w) in spans().items()))
    sys.exit(0)
