"""The voices of script/voice.tsv: their numbers in the program, and which event script plays each.

    python -X utf8 tools/voice_uses.py

A voice number is file * channels + channel, with a base per file family (8003E564): MEGA_T 0 (32 channels), MEGA_H 0x400
(16), MEGA_Y 0x480 (16), MEGA_S 0x500 (32), MEGA_X 0x580 (8). Dialogue lines name theirs by speaker, group and line
(script opcode 5C, three numbers): row n of the table at 8008355C holds those of voice n. A preview plays voice
0x47E + its own number.
"""
import re
import struct
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import msb

FAMILY = {"T": (0, 32), "H": (0x400, 16), "Y": (0x480, 16), "S": (0x500, 32), "X": (0x580, 8)}
ROWS, ROW_COUNT = 0x8008355C - 0x8000F800, 901
CALL = re.compile(r"(\w+) op5c (\d+) (\d+) (\d+)$")


def number(path, channel):
    """The voice number of a channel of a disc file, or None for a movie."""
    m = re.search(r"MEGA_([THYSX])(\d\d)\.IXA$", path)
    if not m:
        return None
    base, channels = FAMILY[m.group(1)]
    return base + int(m.group(2)) * channels + int(channel)


def table():
    """[(file, channel, start, end, Japanese, English)] of script/voice.tsv (columns: docs/re/subtitles.md)."""
    head, *lines = (ROOT / "script/voice.tsv").read_text(encoding="utf-8").splitlines()
    names, out = head.split("\t"), []
    for line in lines:
        r = dict(zip(names, line.split("\t"), strict=True))
        out.append((r["file"], int(r["channel"]), float(r["start"]), float(r["end"]), r["jp"], r["en"]))
    return out


def main():
    exe = (ROOT / "work/disc/tree/SLPS_009.25").read_bytes()
    calls = defaultdict(list)
    for name, path in msb.scripts().items():
        lines = msb.listing(path.read_bytes()).splitlines()
        for k, line in enumerate(lines):
            m = CALL.match(line)
            if m:
                after = next((x for x in lines[k + 1:k + 3] if " text " in x), "")
                calls[tuple(int(m[i]) for i in (2, 3, 4))].append((name, m[1], after[:60]))
    seen = set()
    for f, ch, *_ in table():
        v = number(f, ch)
        if v is None or v >= 0x400 or v in seen:
            continue
        seen.add(v)
        key = struct.unpack_from("<3h", exe, ROWS + 8 * v)
        print(f"{f} {ch} = voice {v}, line {key}: {calls.get(key) or 'no script plays it'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
