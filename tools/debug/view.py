"""Show any string in the game's own dialogue box and shoot it (tools/debug/viewer.lua).

    python -X utf8 tools/debug/view.py MEGA05_1:0-19          # strings 0..19 of a script (numbered in file order)
    python -X utf8 tools/debug/view.py MEGA05_1               # every string of that script
    python -X utf8 tools/debug/view.py SLPS:0x077268          # a string of the program, by id (or exe:0x80085BA0, by RAM address)
    python -X utf8 tools/debug/view.py "text:Hello{nl}world"  # any test line, in the codes of tbl/en.tbl

Ids can be mixed. --build marker (or en) shows the strings of build/megaseed_marker.cue instead of the original's.
--window N draws in another of the game's windows (docs/re/engine.md), such as 18 for the memory card messages.
Output: work/qa/view/v<N>.png (N = position in the list, names in log.txt) and sheet.png.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "tools"))
import msb
from skill import SCRIPTS

TREE = ROOT / "work/disc/tree"
EXE = "SLPS_009.25"
EXE_BASE = 0x8000F800
WAIT = b"\x04"
OUT = ROOT / "work/qa/view"


def disc_file(path, build):
    """A disc file as the build has it: the changed copy if there is one."""
    changed = ROOT / f"work/disc/patched/megaseed_{build}" / path
    return (changed if build and changed.is_file() else TREE / path).read_bytes()


def body(ins):
    raw = ins.body
    return raw[:-1] if raw.endswith(b"\0") else raw  # not split at the first 00: {wait} arguments hold some


def script_strings(name, build=None):
    paths = msb.scripts()
    if name not in paths:
        sys.exit(f"no script {name}")
    data = disc_file(paths[name].relative_to(TREE).as_posix(), build)
    return [body(i) for i in msb.parse(data) if i.op == msb.TEXT]


def items(specs, build=None):
    """[(id, bytes)]: what the viewer draws. A string with no wait code at its end gets one."""
    out = []
    for spec in specs:
        if spec.startswith("text:"):
            import entext
            # the original program has no proportional letters
            out.append(("text", entext.encode(spec[5:].replace("\\n", "{nl}"), prop=bool(build))))
        elif spec.startswith(("exe:", "SLPS:")):
            data, at = disc_file(EXE, build), int(spec.split(":")[1], 16)
            if spec.startswith("SLPS:"):
                at += EXE_BASE
                if build:
                    at = json.loads((ROOT / f"build/gen/megaseed_{build}_strings.json").read_text())[spec]
            at -= EXE_BASE
            out.append((spec, data[at:data.index(b"\0", at)]))
        else:
            m = re.fullmatch(r"(\w+)(?::(\d+)(?:-(\d+))?)?", spec)
            if not m:
                sys.exit(f"bad id {spec}")
            strings = script_strings(m[1], build)
            first = int(m[2] or 0)
            last = int(m[3] or m[2]) if m[2] else len(strings) - 1
            if last >= len(strings):
                sys.exit(f"{m[1]} has {len(strings)} strings")
            out += [(f"{m[1]}:{n}", strings[n]) for n in range(first, last + 1)]
    return [(i, s if s[-1:] in (b"\x03", WAIT) else s + WAIT) for i, s in out]


CHUNK_BYTES = 0x1C00  # viewer.lua's scratch buffer


def waits(s):
    """How many wait codes (03, 04) a string has: one shot each. 01 and 06 take one byte, 02 takes two."""
    i = n = 0
    while i < len(s):
        c = s[i]
        n += c in (3, 4)
        lead = 0x81 <= c <= 0x9F or 0xE0 <= c <= 0xFC
        i += 2 if lead or c in (1, 6) else 3 if c == 2 else 1
    return n


def pages(listed):
    """(chunks, names): the strings joined into as few buffers as fit, and the id behind each wait."""
    chunks, names, cur = [], [], b""
    for ident, s in listed:
        part = b"\x05\x01\x0f" + s  # clear the box, white text
        if len(part) >= CHUNK_BYTES:
            sys.exit(f"{ident} is longer than the viewer's buffer")
        if len(cur) + len(part) >= CHUNK_BYTES:
            chunks.append(cur)
            cur = b""
        cur += part
        count = waits(s)
        names += [ident] if count == 1 else [f"{ident}#{p + 1}" for p in range(count)]
    return chunks + [cur], names


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="+")
    ap.add_argument("--rom", help="disc to run (default: the build's, or the original)")
    ap.add_argument("--build", choices=("en", "marker"))
    ap.add_argument("--window", type=int)
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    a.rom = a.rom or (f"build/megaseed_{a.build}.cue" if a.build else
                      "rom/Shinseiden Megaseed - Fukkatsu-hen (Japan).cue")
    listed = items(a.ids, a.build)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("v*.png"):
        old.unlink()
    lua = out.parent / f"{out.name}_items.lua"
    chunks, names = pages(listed)
    lua.write_text("CHUNKS = {\n" + "".join(f'"{c.hex()}",\n' for c in chunks) + "}\nNAMES = {\n" +
                   "".join(f'"{n}",\n' for n in names) + "}\n", encoding="utf-8", newline="\n")
    r = subprocess.run([sys.executable, "-X", "utf8", str(Path(SCRIPTS) / "emu.py"), a.rom, "--out", str(out),
                        "--debugger", "--script", str(lua), "--script", "tools/debug/warp.lua",
                        "--script", "tools/debug/viewer.lua", "--var", "SCENE='s2'",
                        *([] if a.window is None else ["--var", f"IN_WINDOW={a.window}"]),
                        "--frames", str(6000 + 500 * len(names))], cwd=ROOT, stdin=subprocess.DEVNULL)
    shots = sorted(out.glob("v*.png"))
    log = (out / "log.txt").read_text(errors="replace") if (out / "log.txt").is_file() else ""
    done = f"VIEWED {len(names)}" in log
    if shots:
        subprocess.run([sys.executable, "-X", "utf8", str(Path(SCRIPTS) / "sheet.py"), *map(str, shots),
                        "--div", "1", "--out", str(out / "sheet.png")], cwd=ROOT, stdin=subprocess.DEVNULL)
    print(f"{len(listed)} strings, {len(shots)}/{len(names)} pages shot, {'all shown' if done else 'NOT all shown'}")
    return 0 if done and not r.returncode else 1


if __name__ == "__main__":
    sys.exit(main())
