"""The redrawn pictures: every surveyed one is drawn, nothing outside its text changes, the files still unpack."""
import struct
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import gfx_en
import insert
import lzss

pytestmark = pytest.mark.skipif(not (insert.TREE / "DATA").is_dir(), reason="needs the unpacked disc")


@pytest.fixture(scope="module")
def made():
    return gfx_en.files()


def old(path):
    return (gfx_en.TREE / path).read_bytes()


def test_every_surveyed_picture_has_a_row():
    rows = {(path, part) for path, part, *_ in gfx_en.rows()}
    names = {p.name for p in (gfx_en.TREE / "DATA/SYS/TITLE").glob("ST_*.CHR")}
    assert names == {Path(p).name for p, _ in rows if "/TITLE/" in p} and len(names) == 20
    previews = {p.name for p in (gfx_en.TREE / "DATA/ANIME/Y").glob("YOKOKU*.ANI")}
    for part in ("#1", "#6"):
        assert previews == {Path(p).name for p, k in rows if k == part}
    data = old("DATA/SYS/ROLL.DAT")
    first = data.find(b"CHAR")
    drawn = {f"{at:x}" for at in struct.unpack_from(f"<{first // 4}I", data) if gfx_en.Char(data[at:]).w > 8}
    assert drawn == {part for path, part in rows if path.endswith("ROLL.DAT")}


def test_only_the_text_changes(made):
    for path, part, style, _, _ in gfx_en.rows():
        if style not in gfx_en.STYLES:
            continue
        pair = []
        for data in (old(path), made[path]):
            if part[0] == "#":
                raw = list(lzss.blocks(data))[int(part[1:])][1]
                data = raw[raw.find(b"CHAR"):]
            pair.append(gfx_en.Char(data))
        a, b = pair
        x0, y0, x1, y1 = gfx_en.STYLES[style]["clear"]
        assert a.px.shape == b.px.shape and (a.pal == b.pal).all(), path
        changed = a.px != b.px
        assert changed[y0:y1, x0:x1].any(), f"{path}: nothing drawn"
        changed[y0:y1, x0:x1] = False
        assert not changed.any(), f"{path}: a pixel outside the text changed"


def test_previews_keep_their_other_parts(made):
    for path, data in made.items():
        if path.endswith(".ANI"):
            before, after = list(lzss.blocks(old(path))), list(lzss.blocks(data))
            assert len(data) == len(old(path)) and [b[0] for b in before] == [b[0] for b in after]
            assert all(a[1] == b[1] for n, (a, b) in enumerate(zip(before, after)) if n not in (1, 6)), path


def test_tags_hold_no_japanese(made):
    pic = gfx_en.Char(made["DATA/SYS/LUPPART.CHR"])
    was = gfx_en.Char(old("DATA/SYS/LUPPART.CHR"))
    left = gfx_en.TAG["left"]
    assert (pic.px[:, :left] == was.px[:, :left]).all() and (pic.px[82:] == was.px[82:]).all()
    assert np.isin(pic.px[17:81, left:], (gfx_en.TAG["ink"],)).sum() < np.isin(was.px[17:81, left:], (15,)).sum()


def test_staff_roll_offsets(made):
    data = made["DATA/SYS/ROLL.DAT"]
    first = data.find(b"CHAR")
    table = struct.unpack_from(f"<{first // 4}I", data)
    assert len(table) == 175 and all(data[at:at + 4] == b"CHAR" and at % 4 == 0 for at in table)
    assert max(gfx_en.Char(data[at:]).w for at in table) <= 256
