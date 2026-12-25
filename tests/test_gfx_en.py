"""The redrawn pictures: every surveyed one is drawn, nothing outside its text changes, the files still unpack."""
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import gfx
import gfx_en
import insert
import lzss
from skill import SCRIPTS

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


def images(path, part, style, data):
    if style in gfx_en.CREDIT:
        return gfx.tim(data)
    if part[0] == "#":
        raw = list(lzss.blocks(data))[int(part[1:])][1]
        data = raw[raw.find(b"CHAR"):]
    return gfx_en.Char(data).image()


def test_the_cleared_boxes_hold_all_the_japanese(made, tmp_path):
    """The skill's rectcover.py: no stroke of the original runs out of the box that is cleared, and no pixel outside the
    box differs in the redrawn picture, the title pictures' credits included."""
    tool = Path(SCRIPTS) / "rectcover.py"
    if not tool.is_file():
        pytest.skip("needs the skill's scripts")
    boxes = {**gfx_en.STYLES, **gfx_en.CREDIT}

    def one(job):
        n, (path, part, style, _, _) = job
        x0, y0, x1, y1 = boxes[style]["clear"]
        for name, data in (("old", old(path)), ("new", made[path])):
            images(path, part, style, data).convert("RGB").save(tmp_path / f"{n}_{name}.png")
        run = subprocess.run([sys.executable, "-X", "utf8", str(tool), str(tmp_path / f"{n}_old.png"),
                              f"{x0},{y0},{x1 - x0},{y1 - y0}", "--new", str(tmp_path / f"{n}_new.png")],
                             stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8")
        return "" if run.returncode == 0 else f"{path} {part}: {run.stdout}{run.stderr}"

    jobs = [r for r in gfx_en.rows() if r[2] in boxes]
    assert {r[2] for r in jobs} == set(boxes)
    with ThreadPoolExecutor(6) as pool:
        bad = [x for x in pool.map(one, enumerate(jobs)) if x]
    assert not bad, "\n".join(bad)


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


def test_an_edited_block_keeps_the_packed_bytes_it_can():
    data = bytes(range(256)) * 40
    block = lzss.encode(data)
    assert lzss.encode(data, like=block) == block
    edited = data[:5000] + b"\xEE" * 40 + data[5040:]
    new = lzss.encode(edited, like=block)
    assert lzss.decode(new)[0] == edited
    assert len(new) < len(block) + 100


def test_the_road_marking_changes_only_its_tiles(made):
    for name in ("MAP10", "MAP21"):
        path = f"DATA/MAP/{name}.MAP"
        was, now = old(path), made[path]
        start = struct.unpack_from("<I", was, 4)[0]
        assert now[:start] == was[:start]
        a, b = (lzss.decode(d[start:])[0] for d in (was, now))
        cells = lzss.decode(was[8:])[0][-160 - 36 * 36 * 4:-160]
        allowed = np.zeros(len(a) - 24 * 512, bool).reshape(-1, 256)
        for r, c in gfx_en.ROAD_CELLS:
            x, y = gfx_en.tile_origin(cells[(r * 36 + c) * 4])
            allowed[y:y + 23, x:x + 48] |= gfx_en.diamond()
        changed = np.frombuffer(a, np.uint8) != np.frombuffer(b, np.uint8)
        assert not changed[:24 * 512].any() and changed.any()
        assert not (changed[24 * 512:].reshape(-1, 256) & ~allowed).any(), path


def test_staff_roll_offsets(made):
    data = made["DATA/SYS/ROLL.DAT"]
    first = data.find(b"CHAR")
    table = struct.unpack_from(f"<{first // 4}I", data)
    assert len(table) == 175 and all(data[at:at + 4] == b"CHAR" and at % 4 == 0 for at in table)
    assert max(gfx_en.Char(data[at:]).w for at in table) <= 256
