"""Names the strings logged by tools/debug/human_hook.lua (skill: humanqa.py --text-convert).

    --text-convert tools/debug/human_text.py:convert

convert(in_dir, out_dir): each log.txt under in_dir becomes a log.txt with "TEXT <key>" lines, keys as in
build/strings.tsv (tools/qa_cover.py --only-table writes it). A script string is found by its offset and its first
bytes in the scripts of the last build; if the offset moved since, by its bytes alone when only one string has them.
"""
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "tools"))
import insert
import msb

STRINGS = ROOT / "build/strings.tsv"
PATCHED = ROOT / "work/disc/patched/megaseed_en"
MAX = 48


def script_strings():
    """({(offset, first bytes): [key]}, {first bytes: [key]}) of the built scripts."""
    keys = dict(line.split("\t") for line in STRINGS.read_text(encoding="utf-8").splitlines())
    exact, loose = defaultdict(list), defaultdict(list)
    for name, disc_path, entries in insert.scripts():
        patched = PATCHED / disc_path
        data = (patched if patched.is_file() else insert.TREE / disc_path).read_bytes()
        slots = [i for i in msb.parse(data) if i.op == msb.TEXT]
        for e, slot in zip(entries, slots, strict=True):
            head = slot.body.split(b"\0")[0][:MAX].hex()
            exact[slot.at + 3, head].append(keys[e["id"]])
            loose[head].append(keys[e["id"]])
    return exact, loose


def key_of(line, exact, loose):
    part = line.split()
    if len(part) == 2 and part[0] == "EXE":
        return part[1]
    if len(part) == 3 and part[0] == "MSB":
        for found in (exact.get((int(part[1], 16), part[2])), loose.get(part[2])):
            if found and len(found) == 1:
                return found[0]
    return None


def convert(in_dir, out_dir):
    exact, loose = script_strings()
    for n, log in enumerate(sorted(Path(in_dir).rglob("log.txt"))):
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
        found = [k for k in (key_of(line, exact, loose) for line in lines) if k]
        out = Path(out_dir) / log.parent.relative_to(in_dir) / "log.txt"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("".join(f"TEXT {k}\n" for k in found), encoding="utf-8", newline="\n")
