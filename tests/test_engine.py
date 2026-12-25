"""The English engine and the inserter: hooks, load delays, strings, line breaks (docs/re/engine.md)."""
import json
import re
import struct
import sys
from pathlib import Path

import capstone
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import entext
import font
import insert
import msb

pytestmark = pytest.mark.skipif(not (insert.TREE / insert.EXE_PATH).is_file() or not insert.ARMIPS.is_file(),
                                reason="needs the unpacked disc and armips")


@pytest.fixture(scope="module")
def marker():
    return insert.build_exe("marker", "test_marker")


@pytest.fixture(scope="module")
def plain():
    return insert.build_exe("en", "test_en")


def engine_writes(name):
    lines = (ROOT / f"build/{name}_writes.txt").read_text(encoding="utf-8").splitlines()
    return [int(line.split()[0], 16) for line in lines if line.endswith(" engine.asm")]


def test_engine_only_writes_its_hooks(plain):
    # the .org lines of engine.asm, and nothing over 0x80 bytes after one
    source = "".join((ROOT / "asm" / f).read_text(encoding="utf-8") for f in ("engine.asm", "subs.asm"))
    orgs = [int(m, 16) - insert.BASE for m in re.findall(r"^\.org (0x8[0-9A-Fa-f]+)", source, re.M)]
    ext = insert.EXT_START - insert.BASE
    for at in engine_writes("test_en"):
        assert at >= ext or any(o <= at < o + 0x80 for o in orgs), hex(at)


def test_no_register_is_read_in_its_load_delay_slot(plain):
    """The console gives the old value to the instruction after a load; emulators may hide that."""
    md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 | capstone.CS_MODE_LITTLE_ENDIAN)
    sym = (ROOT / "build/gen/test_en.sym").read_text(encoding="utf-8")
    first = int(re.search(r"([0-9A-F]{8}) CodeProportional", sym, re.I)[1], 16)
    last = max(insert.BASE + a for a in engine_writes("test_en") if insert.BASE + a < insert.POOL_START)
    sub = {n: int(re.search(rf"([0-9A-F]{{8}}) {n}\b", sym, re.I)[1], 16) for n in ("VoiceId", "SubCodeEnd")}
    code = [*md.disasm(plain[first - insert.BASE:insert.POOL_START - insert.BASE], first),
            *md.disasm(plain[sub["VoiceId"] - insert.BASE:sub["SubCodeEnd"] - insert.BASE], sub["VoiceId"])]
    assert code[-1].address == sub["SubCodeEnd"] - 4    # nothing the disassembler stopped at
    previous, seen = None, 0
    for i in code:
        if previous and previous.mnemonic in ("lw", "lh", "lhu", "lb", "lbu"):
            loaded = previous.op_str.split(", ")[0]
            ops = i.op_str.split(", ")
            reads = ops if i.mnemonic[0] in "sb" or i.mnemonic in ("jr", "mult", "multu", "div") else ops[1:]
            assert not any(re.search(re.escape(loaded) + r"\b", o) for o in reads), f"{i.address:#x} {i.mnemonic} {i.op_str}"
        previous, seen = i, seen + 1
    assert seen > 100 and last >= first


def test_program_strings_are_found_where_the_code_looks(marker):
    """Follow each pointer and each lui/addiu pair of the built program: all give the string's new address."""
    where = json.loads((ROOT / "build/gen/test_marker_strings.json").read_text())
    exe, pairs = insert.Exe(), 0
    for _, e in insert.entries():
        for slot in e["ptrs"]:
            assert struct.unpack_from("<I", marker, int(slot, 16))[0] == where[e["id"]], e["id"]
        for ref in e["code_refs"]:
            pc = int(ref["pc"], 16)
            lui = exe.find_lui(pc) if ref["kind"] == "pair" and pc not in insert.NOT_A_REF else None
            if lui:
                high = struct.unpack_from("<H", marker, lui - insert.BASE)[0]
                low = struct.unpack_from("<h", marker, pc - insert.BASE)[0]
                assert (high << 16) + low == where[e["id"]], (e["id"], hex(pc))
                pairs += 1
        at = where[e["id"]] - insert.BASE
        if int(e["offset"], 16) != insert.TITLE and re.search(r"[\u3041-\u30ff\u4e00-\u9fff]", e["jp"]):
            text = marker[at:marker.index(b"\0", at)].decode("ascii")
            assert f"{int(e['offset'], 16):X}"[:5] in text, (e["id"], text)
    assert pairs > 50


def test_every_script_string_shows_its_id():
    table = entext.table()
    for name, disc_path, items in insert.scripts():
        built = insert.build_script(name, disc_path, items, "marker")
        texts = [i.body for i in msb.parse(built) if i.op == msb.TEXT]
        assert len(texts) == len(items)
        for e, raw in zip(items, texts):
            text = table.decode(raw, length=len(raw))[0]
            if re.search(r"[\u3041-\u30ff\u4e00-\u9fff]", re.sub(r"\{[^}]*\}", "", e["jp"])):
                assert e["id"].split(":")[1] in text, (e["id"], text)
            assert not re.search(r"[\u3041-\u30ff\u4e00-\u9fff]", text), (e["id"], text)


def test_untranslated_scripts_stay_as_they_were():
    for name, disc_path, items in insert.scripts():
        if not any(e["en"] for e in items):
            assert insert.build_script(name, disc_path, items, "en") == (insert.TREE / disc_path).read_bytes()


@pytest.mark.parametrize("text", ["word " * 60, "{color:0E}Name{color:0F}{nl} " + "Some words of many lengths. " * 9])
def test_lines_break_at_words_inside_the_box(text):
    out = entext.Page().add(text)
    assert max(entext.line_px(out)) <= entext.DIALOGUE
    assert re.sub(r"\{(br|pause|indent)\}", " ", out).split() == text.split()


def test_strings_that_share_a_line_break_at_words_too():
    start = "word " * 9
    for end in ("", "{end}"):
        page = entext.Page()
        assert page.add(start + end) == start + end
        assert page.add("sesquipedalian end" + end) == "{br}sesquipedalian end" + end  # the space is in the string before
        page = entext.Page()
        page.add(start.strip() + end)
        assert page.add(" sesquipedalian end" + end) == "{br}sesquipedalian end" + end


def test_a_colored_word_is_not_torn():
    out = entext.Page().add("word " * 8 + "{color:0E}Yui{color:0F}'s-sesquipedalian friend")
    assert "Yui{color:0F}'s-sesquipedalian" in out
    assert out.index("{br}") < out.index("Yui")


def test_a_page_never_scrolls_unread_text():
    out = entext.Page().add("word " * 200)
    for part in out.split("{pause}"):
        assert part.count("{br}") <= entext.DIALOGUE_ROWS


def test_every_letter_has_a_width_that_covers_its_ink():
    data = font.font(font.FONT.read_bytes())
    for code, (first, width) in font.spans(data).items():
        if code == 0x20:
            continue
        for row in font.glyph(data, code):
            cols = [c for c in range(8) if row & 0x80 >> c]
            assert not cols or first <= cols[0] and cols[-1] - first < width, chr(code)
