"""Subtitles for speech with no text on screen: script/voice.tsv -> the tables asm/subs.asm reads (docs/re/subtitles.md).

    python -X utf8 tools/subs.py        # every subtitle with its times, and the fastest ones

A line too long for two rows is cut at a sentence, a comma or a word, and each part gets its share of the time.
"""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import entext
import voice_uses

WIDTH = 256             # of the picture the text is drawn into
LEFT = 3                # free on each side: the outline needs 1, the engine 2
ROW_Y = (1, 14)         # first pixel row of each of the two lines; one line alone takes the lower
MOVIE = 0x7000          # the id of a movie's track: MOVIE + its number in the table at 80086800
MOVIES = {"STR/OPF.STR": 0}
RATE = 60               # the game's clock (800A0250) ticks once per screen refresh
MIN_SECONDS = 1.0
LETTERS_PER_SECOND = 15 # wanted; the voice sets the limit
# First screen row of the text, by where it is spoken
TOP = {"movie": 200, "preview": 178, "game": 24}
# These have their words on screen already (MEGA12A4 and MEGA12B1, MEGA13A4)
ON_SCREEN = {("XA2/MEGA_T25.IXA", 14), ("XA2/MEGA_T26.IXA", 1)}


def px(text):
    return sum(entext.char_px(c) for c in text)


def rows(text):
    """The text on one row or two about as wide as each other, or None if it needs more."""
    room = WIDTH - 2 * LEFT
    if px(text) <= room:
        return [text]
    words = text.split(" ")
    cuts = [(" ".join(words[:k]), " ".join(words[k:])) for k in range(1, len(words))]
    cuts = [c for c in cuts if max(map(px, c)) <= room]
    return list(min(cuts, key=lambda c: max(map(px, c)))) if cuts else None


def parts(text):
    """The text as subtitles that fit: cut in two, near the middle, at the best kind of place."""
    if rows(text):
        return [text]
    best = None
    for k, ch in enumerate(text):
        if ch != " ":
            continue
        kind = 0 if text[k - 1] in ".?!" else 1 if text[k - 1] in ",:;" else 2
        share = min(k, len(text) - k) / len(text)
        rank = (kind if share > 0.25 else 3, -share)
        if best is None or rank < best[0]:
            best = rank, k
    k = best[1]
    return parts(text[:k]) + parts(text[k + 1:])


def cues(start, end, text):
    """[(first tick, end tick, rows)] of one spoken line."""
    cut = parts(text)
    total, at, out = sum(map(len, cut)), start, []
    for p in cut:
        till = at + (end - start) * len(p) / total
        out.append((round(at * RATE), round(till * RATE), rows(p)))
        at = till
    return out


def tracks():
    """[(id, screen row, [(first tick, end tick, rows)])]."""
    found = {}
    for f, ch, start, end, _, en in voice_uses.table():
        if (f, ch) in ON_SCREEN:
            continue
        if f in MOVIES:
            key, place = MOVIE + MOVIES[f], "movie"
        else:
            key, place = voice_uses.number(f, ch), "preview" if "MEGA_Y" in f else "game"
        found.setdefault(key, (TOP[place], []))[1].extend(cues(start, max(end, start + MIN_SECONDS), en))
    return [(key, top, unhurried(sorted(c))) for key, (top, c) in found.items()]


def unhurried(items):
    """A subtitle too short to read stays on into the silence after it."""
    out = []
    for k, (first, end, lines) in enumerate(items):
        need = first + round(sum(map(len, lines)) * RATE / LETTERS_PER_SECOND)
        limit = items[k + 1][0] if k + 1 < len(items) else end + RATE
        out.append((first, max(end, min(need, limit)), lines))
    return out


def pack_cue(first, end, lines):
    out = bytearray(struct.pack("<HH", first, end))
    for k, (y, line) in enumerate(zip(ROW_Y[-len(lines):], lines)):
        if not line.isascii() or not line.isprintable():
            raise SystemExit(f"subtitle with a letter the font lacks: {line!r}")
        out += bytes([10] if k else []) + bytes([y, (WIDTH - px(line)) // 2]) + line.encode("ascii")
    out += b"\0"
    return bytes(out) + b"\0" * (len(out) % 2)


def build(base, wanted=True):
    """The bytes to put at address base: rows of (id, screen row, address of the cues), id FFFF, then the cues."""
    found = tracks() if wanted else []
    head, body = b"", b""
    start = base + 8 * len(found) + 4
    for key, top, items in found:
        for a, b in zip(items, items[1:]):
            if a[1] > b[0]:
                raise SystemExit(f"subtitles overlap: {a} {b}")
        head += struct.pack("<HHI", key, top, start + len(body))
        body += b"".join(pack_cue(*c) for c in items) + b"\xff\xff"
    return head + b"\xff\xff\0\0" + body


def main():
    speeds = []
    for key, top, items in tracks():
        print(f"voice {key:X}, row {top}")
        for first, end, lines in items:
            print(f"  {first / RATE:6.2f}-{end / RATE:6.2f}  " + " / ".join(lines))
            speeds.append((sum(map(len, lines)) * RATE / (end - first), " / ".join(lines)))
    speeds.sort(reverse=True)
    print(f"{len(speeds)} subtitles, {len(build(0x80100000))} bytes. Fastest, letters per second:")
    for s, line in speeds[:12]:
        print(f"  {s:4.1f}  {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
