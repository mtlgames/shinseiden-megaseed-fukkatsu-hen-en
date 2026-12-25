"""Put the English into the disc files: the font, the event scripts and the program (used by tools/build.py).

files(mode) returns {disc path: bytes}. Modes:
  en       the translation; a string with no English stays Japanese
  marker   every string replaced by its id and filler (tools/marker.py): the width and coverage test

Every write into the program goes through Exe.put, which checks the bytes it replaces against the original and logs them
to build/<name>_writes.txt.
"""
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

import capstone

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import entext
import flow
import font
import gfx_en
import marker
import msb
import subs

TREE = ROOT / "work/disc/tree"
EXE_PATH = "SLPS_009.25"
BASE = 0x8000F800           # RAM address of file offset 0
EXT_START = 0x800CD950      # end of the program's memory: the heap began here
POOL_START = 0x800CE000     # engine code before, moved strings after
SUB_START = 0x800D1050      # the strings end here: subtitle code and its picture (asm/subs.asm)
EXT_END = 0x800D1D50        # the heap begins here now
ARMIPS = ROOT / "tools/armips/armips.exe"
# Strings the code copies word by word instead of pointing at: (offset, bytes it copies, the 00 included)
INLINE = {0x08CC4: 13, 0x90410: 7, 0x90418: 7}
# Code that computes a string's address for another reason: the end of the 0x200-byte save header, copied from 80086868.
NOT_A_REF = {0x8005E660}
TITLE, TITLE_MAX =0x7706C, 64    # name in the memory card screen: the console only draws two-byte characters


def entries():
    """[(json path, entry)] of the program's strings."""
    for path in sorted((ROOT / "script/slps").glob("*.json")):
        for e in json.loads(path.read_text(encoding="utf-8"))["entries"]:
            yield path, e


def scripts():
    """[(name, disc path, entries)] of the event scripts."""
    for path in sorted((ROOT / "script/macro").glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        yield path.stem, doc["file"], doc["entries"]


# ---- event scripts

def english(entry, mode, window):
    """The English for one entry, codes included, or "" to keep the Japanese."""
    if mode == "marker":
        return marker.script_text(entry, window)
    return entry["en"]


TAIL = "{br}{end}"


def joined(texts, every):
    """The texts of one page run on where the Japanese broke a line: a sentence that goes on in the next string gets a
    space for its line break. every=True does it after a full stop too."""
    out = list(texts)
    for k in range(len(out) - 1):
        text = out[k]
        if text.endswith(TAIL) and not text.endswith("{pause}" + TAIL) and out[k + 1][:1] not in ("{", " ", ""):
            words = text[:-len(TAIL)].rstrip()
            if every or words[-1:] not in tuple('.!?":}'):
                out[k] = words + " {end}"
    return out


WIDOW = re.compile(r"([^\s{}]+ [^\s{}]+) ([^\s{}]+)\{br\}([^\s{}]+)(?=\{(?:page|pause|br)\})")


def balanced(text):
    """A wrap that left one word alone at the end of its line takes the word before it along (the line above keeps
    two words or more; rows and pauses stay as they were)."""
    return WIDOW.sub(r"\1{br}\2 \3", text)


def lay_pages(name, texts):
    """[(string numbers, their texts with line breaks, breaks that needed an added pause)] for each page of a script.

    Strings that share a page are broken together, in the order the script draws them.
    """
    places = flow.walk((msb.scripts()[name]).read_bytes())
    pages = {}
    for n in [n for n in places if n in texts] + [n for n in texts if n not in places]:
        pages.setdefault(places.get(n, (0, -n - 1)), []).append(n)
    out = []
    for numbers in pages.values():
        plain = [texts[n] for n in numbers]
        best = None
        for tried in (joined(plain, False), joined(plain, True)):
            page = entext.Page()
            laid = [page.add(t) for t in tried]
            if best is None or page.paused < best[1]:
                best = laid, page.paused
        out.append((numbers, [balanced(t) for t in best[0]], best[1]))
    return out


def lay_out(name, texts):
    """({number: text with its line breaks}, added pauses) of one script; texts = {number: English}."""
    pages = lay_pages(name, texts)
    return {n: t for numbers, laid, _ in pages for n, t in zip(numbers, laid)}, sum(p for *_, p in pages)


def build_script(name, disc_path, items, mode):
    data = (TREE / disc_path).read_bytes()
    ins = msb.parse(data)
    slots = [i for i in ins if i.op == msb.TEXT]
    if len(slots) != len(items):
        raise SystemExit(f"{name}: {len(items)} entries, {len(slots)} strings in the script")
    places = flow.walk(data)
    texts = {}
    for n, e in enumerate(items):
        en = english(e, mode, places.get(n, (0, 0))[0])
        if en:
            texts[n] = en
    laid, _ = lay_out(name, texts)
    for n, text in laid.items():
        slots[n].body = entext.encode(text)
    out = msb.build(ins, data[:msb.HEAD])
    if len(out) > 0xFFFF:
        raise SystemExit(f"{name}: {len(out)} bytes, the game counts a script's size in 16 bits")
    return out


# ---- the program

class Exe:
    def __init__(self):
        self.orig = (TREE / EXE_PATH).read_bytes()
        size = (EXT_END - BASE + 0x7FF) & ~0x7FF
        self.data = bytearray(self.orig.ljust(size, b"\0"))
        self.log = []
        self.where = {}     # id: RAM address in this build (build/gen/<name>_strings.json, for tools/debug/view.py)
        self.pool = POOL_START
        self.moved = {}
        md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 | capstone.CS_MODE_LITTLE_ENDIAN)
        md.skipdata = True
        self.md = md

    def put(self, off, new, why):
        old = self.orig[off:off + len(new)].ljust(len(new), b"\0")
        if self.data[off:off + len(new)] != old and self.data[off:off + len(new)] != new:
            raise SystemExit(f"{why}: {off:#x} was written before")
        self.log.append(f"{off:X} {old.hex()} {new.hex()} {why}")
        self.data[off:off + len(new)] = new

    def room(self, entry, starts):
        """Bytes from the entry to the next string or to the next word boundary after it."""
        off = int(entry["offset"], 16)
        end = off + entry["len"]
        limit = (end + 3) & ~3
        while end < limit and self.orig[end] == 0 and end not in starts:
            end += 1
        return end - off

    def find_lui(self, pc):
        """The lui that feeds the addiu at pc, if nothing else uses it; (lui address, register)."""
        words = {i.address: i for i in self.md.disasm(self.orig[pc - 0x80 - BASE:pc + 0x84 - BASE], pc - 0x80)}
        me = words[pc]
        dst, src = me.op_str.split(", ")[:2]
        at = pc - 4
        while at in words:
            i = words[at]
            ops = i.op_str.split(", ")
            if i.mnemonic == "lui" and ops[0] == src:
                break
            if i.mnemonic in ("jr", "j") or ops[0] == src and i.mnemonic[0] not in "sb":
                return None
            at -= 4
        else:
            return None
        between = [words[a] for a in range(at + 4, pc, 4)]
        if any(re.search(re.escape(src) + r"\b", i.op_str) for i in between):
            return None
        if dst != src:
            after = [words[a] for a in range(pc + 4, pc + 0x80, 4) if a in words]
            for i in after:
                ops = i.op_str.split(", ")
                if src in ops[1:] or f"({src})" in i.op_str or i.mnemonic[0] in "sb" and src in ops:
                    return None
                if ops[0] == src or i.mnemonic in ("jal", "jr"):
                    break
        return at

    def point(self, entry, addr):
        """Every reference to the entry now gives addr. None if one of them can't be changed."""
        ram, edits = int(entry["ram"], 16), []
        for slot in entry["ptrs"]:
            off = int(slot, 16)
            if struct.unpack_from("<I", self.orig, off)[0] != ram:
                raise SystemExit(f"{entry['id']}: slot {off:#x} does not hold {ram:#x}")
            edits.append((off, struct.pack("<I", addr)))
        for ref in entry["code_refs"]:
            pc = int(ref["pc"], 16)
            if pc in NOT_A_REF:
                continue
            if ref["kind"] != "pair":
                return None
            lui = self.find_lui(pc)
            if lui is None:
                return None
            hi, lo = struct.unpack_from("<I", self.orig, lui - BASE)[0], struct.unpack_from("<I", self.orig, pc - BASE)[0]
            lo_part = lo & 0xFFFF
            if ((hi & 0xFFFF) << 16) + (lo_part - 0x10000 if lo_part & 0x8000 else lo_part) != ram:
                raise SystemExit(f"{entry['id']}: {lui:#x}/{pc:#x} do not give {ram:#x}")
            edits.append((lui - BASE, struct.pack("<I", hi & 0xFFFF0000 | (addr + 0x8000) >> 16)))
            edits.append((pc - BASE, struct.pack("<I", lo & 0xFFFF0000 | addr & 0xFFFF)))
        return edits

    def add(self, raw, why):
        """Put the bytes into the pool; their address."""
        addr = self.pool
        if addr + len(raw) > SUB_START:
            raise SystemExit(f"{why}: the text pool is full, raise SUB_START and EXT_END in tools/insert.py")
        self.put(addr - BASE, raw, why)
        self.pool = (addr + len(raw) + 3) & ~3
        return addr

    def add_string(self, entry, raw, starts):
        off = int(entry["offset"], 16)
        if off in INLINE:
            size = INLINE[off]
            if len(raw) > size:
                raise SystemExit(f"{entry['id']}: {len(raw)} bytes, the code copies {size}")
            self.put(off, raw.ljust(size, b"\0"), entry["id"])
            return
        room = self.room(entry, starts)
        if len(raw) <= room:
            self.put(off, raw.ljust(room, b"\0"), entry["id"])
            return
        addr = self.moved.get(raw)
        edits = self.point(entry, addr or self.pool)
        if edits is None:
            raise SystemExit(f"{entry['id']}: {len(raw)} bytes don't fit its {room}, and it can't be moved")
        if not edits:
            raise SystemExit(f"{entry['id']}: nothing points at it, so it can't be moved")
        if addr is None:
            self.moved[raw] = addr = self.add(raw, entry["id"])
        self.where[entry["id"]] = addr
        for at, new in edits:
            self.put(at, new, entry["id"] + " ref")


# Bytes of the buffer the game writes a formatted line into, by box (the 00 included): docs/re/engine.md
# Save row labels stay fixed-width so "From Start" and "Chapter %2d  Part %d" timestamps align in columns
FIXED_SAVE = {0x008CB8, 0x008CC4, 0x0903F8, 0x090400}
BUFFERS = {"weapon_stat": 24, "status_panel": 16}
SAVE_ROW = 40       # a save's row is put together from "chapter", "half", 4 spaces and hh:mm:ss, the list's title from two
SAVE_PARTS = {"row": ([0x08CB8], [0x903F8, 0x90400], 12), "title": ([0x90410, 0x90418], [0x08CD4], 0)}


def longest(text, raw):
    """Bytes of the string with its numbers printed: %3d takes 3."""
    grown = sum(max(int(re.sub(r"\D", "", f) or 1), 1) - len(f) for f in entext.conversions(text))
    return len(raw) + grown


def check_save_rows(sizes):
    """sizes: {offset: bytes without the 00}."""
    for what, (first, second, rest) in SAVE_PARTS.items():
        total = max(sizes[o] for o in first) + max(sizes[o] for o in second) + rest + 1
        if total > SAVE_ROW:
            raise SystemExit(f"a save {what} can take {total} bytes, the game's buffer holds {SAVE_ROW}")


def title(entry, mode):
    """The save's name in the console's memory card screen, in full-width letters."""
    text = "Megaseed marker" if mode == "marker" else entry["en"].replace("{end}", "")
    if not text:
        return None
    raw = "".join("\u3000" if c == " " else chr(ord(c) + 0xFEE0) for c in text).encode("cp932") + b"\0"
    if len(raw) > TITLE_MAX:
        raise SystemExit(f"{entry['id']}: over {TITLE_MAX // 2 - 1} letters")
    return raw


def build_exe(mode, name):
    exe, sizes = Exe(), {}
    everything = [e for _, e in entries()]
    starts = {int(e["offset"], 16) for e in everything}
    for e in everything:
        off = int(e["offset"], 16)
        exe.where[e["id"]] = off + BASE
        if off == TITLE:
            raw = title(e, mode)
        else:
            text = marker.exe_text(e, INLINE.get(off)) if mode == "marker" else e["en"]
            if text and e["box"] in entext.WRAPPED:
                text = entext.Page(*entext.WRAPPED[e["box"]]).add(text)
            raw = entext.encode(text, prop=(mode != "en" or off not in FIXED_SAVE)) if text else None
            if raw and longest(text, raw) > BUFFERS.get(e["box"], 1 << 16):
                raise SystemExit(f"{e['id']}: {longest(text, raw)} bytes once the numbers are in, "
                                 f"the game's buffer holds {BUFFERS[e['box']]}")
        sizes[off] = (e["len"] if raw is None else longest(text, raw) if off != TITLE else len(raw)) - 1
        if raw is None:
            continue
        if off == TITLE:
            if any(exe.orig[TITLE + e["len"]:TITLE + TITLE_MAX]):
                raise SystemExit("the save title's field is not empty after it")
            exe.put(off, raw.ljust(TITLE_MAX, b"\0"), e["id"])
        else:
            exe.add_string(e, raw, starts)
    check_save_rows(sizes)
    exe.put(0x1C, struct.pack("<I", len(exe.data) - 0x800), "program size in the header")
    sub_table = exe.add(subs.build(exe.pool, mode == "en"), "subtitles")

    out = ROOT / "build" / "gen"
    out.mkdir(parents=True, exist_ok=True)
    (out / "widths.bin").write_bytes(font.table())
    (out / f"{name}_strings.json").write_text(json.dumps(exe.where, indent=0), encoding="utf-8")
    plain, built = out / f"{name}_text.exe", out / f"{name}.exe"
    plain.write_bytes(exe.data)
    built.write_bytes(exe.data)
    # Paths stay relative to the repo root, with forward slashes.
    r = subprocess.run([str(ARMIPS), "asm/engine.asm", "-erroronwarning", "-sym", f"build/gen/{name}.sym",
                        "-strequ", "EXE_OUT", built.relative_to(ROOT).as_posix(),
                        "-strequ", "WIDTHS_BIN", "build/gen/widths.bin",
                        "-equ", "EXT_START", hex(EXT_START), "-equ", "POOL_START", hex(POOL_START),
                        "-equ", "EXT_END", hex(EXT_END), "-equ", "SUB_START", hex(SUB_START),
                        "-equ", "SUB_TABLE", hex(sub_table), "-equ", "SUB_MOVIE", hex(subs.MOVIE)],
                       cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    if r.returncode:
        raise SystemExit("armips failed:\n" + r.stdout + r.stderr)
    done = built.read_bytes()
    if len(done) != len(exe.data):
        raise SystemExit("armips changed the program's size")
    log = [f"pool: {exe.pool - POOL_START} of {SUB_START - POOL_START} bytes"]
    k = 0
    while k < len(done):   # the assembler's own writes, word by word
        if done[k:k + 4] != exe.data[k:k + 4]:
            at = k
            while done[k:k + 4] != exe.data[k:k + 4]:
                k += 4
            old = exe.orig[at:k].ljust(k - at, b"\0")
            if exe.data[at:k] != old:
                raise SystemExit(f"engine.asm writes over text at {at:#x}")
            log.append(f"{at:X} {old.hex()} {done[at:k].hex()} engine.asm")
        else:
            k += 4
    (ROOT / "build" / f"{name}_writes.txt").write_text("\n".join(log[1:] + exe.log) + "\n", encoding="utf-8",
                                                       newline="\n")
    print(f"program: {len(done)} bytes, {len(exe.moved)} strings moved, {log[0]}")
    return done


def files(mode, name):
    out = {font.DISC_PATH: font.font(font.FONT.read_bytes()), EXE_PATH: build_exe(mode, name)}
    grown = 0
    for script, disc_path, items in scripts():
        new = build_script(script, disc_path, items, mode)
        grown = max(grown, len(new))
        if new != (TREE / disc_path).read_bytes():
            out[disc_path] = new
    print(f"scripts: {len(out) - 2} changed, the longest {grown} bytes")
    if mode == "en":
        out.update(gfx_en.files())
    return out
