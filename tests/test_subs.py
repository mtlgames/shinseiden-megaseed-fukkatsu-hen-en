"""Subtitles: every spoken line is in the tables, fits its two rows and can be read (docs/re/subtitles.md)."""
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import insert
import subs
import voice_uses

pytestmark = pytest.mark.skipif(not (insert.TREE / insert.EXE_PATH).is_file(), reason="needs the unpacked disc")
BASE = 0x800CE000


def read_back(data):
    """{id: (screen row, [(first tick, end tick, text)])}, read the way asm/subs.asm does."""
    out, at = {}, 0
    while (key := struct.unpack_from("<H", data, at)[0]) != 0xFFFF:
        _, top, cue = struct.unpack_from("<HHI", data, at)
        at, cue, cues = at + 8, cue - BASE, []
        while (first := struct.unpack_from("<H", data, cue)[0]) != 0xFFFF:
            end, y, x = struct.unpack_from("<HBB", data, cue + 2)
            stop = data.index(b"\0", cue + 4)
            rows = [(y, x, data[cue + 6:stop])]
            if b"\n" in rows[0][2]:
                one, two = rows[0][2].split(b"\n")
                rows = [(y, x, one), (two[0], two[1], two[2:])]
            cues.append((first, end, rows))
            cue = (stop + 2) & ~1
        out[key] = top, cues
    return out


def test_every_line_is_there_and_fits():
    tables = read_back(subs.build(BASE))
    for f, ch, start, *_, en in voice_uses.table():
        if (f, ch) in subs.ON_SCREEN:
            continue
        key = subs.MOVIE + subs.MOVIES[f] if f in subs.MOVIES else voice_uses.number(f, ch)
        said = " ".join(b" ".join(t for _, _, t in rows).decode() for _, _, rows in tables[key][1])
        assert en in said, (f, ch, start)
    for top, cues in tables.values():
        for (first, end, rows), after in zip(cues, [*cues[1:], (1 << 16, 0, [])]):
            assert first < end <= after[0] and end - first >= subs.RATE * 0.8, (first, end, rows)
            assert sum(len(t) for _, _, t in rows) * subs.RATE / (end - first) <= 20, rows
            for y, x, text in rows:
                # the outline needs a free pixel all round, and the engine two at the sides
                assert y >= 1 and y + 11 < 26 and x >= 2 and x + subs.px(text.decode()) <= subs.WIDTH - 2, text
        assert top + 26 <= 240


def test_the_marker_disc_has_none():
    assert subs.build(BASE, False) == b"\xff\xff\0\0"
