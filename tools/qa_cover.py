"""Build build/strings.tsv and run fast string-viewer text coverage across all event script strings.

    python -X utf8 tools/qa_cover.py [--jobs 8] [--only-table]

1. Writes build/strings.tsv:
   - SLPS strings -> their RAM address from build/gen/megaseed_en_strings.json
   - MSB script strings -> synthetic unique hex IDs starting at 0x01000000
2. Runs tools/debug/cover_all.lua across all translated MSB scripts in parallel blocks (no PNGs, fast),
   logging "TEXT <HEXID>" into work/qa/cover/msb_block_NNN/log.txt.
3. Also copies build/strings.tsv into work/qa/cover/.
"""
import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import insert
import msb
from skill import SCRIPTS

STRINGS = ROOT / "build/strings.tsv"
COVER = ROOT / "work/qa/cover"
EMU = str(Path(SCRIPTS) / "emu.py")
EXE_MAP = ROOT / "build/gen/megaseed_en_strings.json"
CHUNK_BYTES = 0x0C00  # stay safely within 0x8000D100..0x8000DD00 (below BIOS/stack area at 0x8000E000+)
WAIT = b"\x04"


def build_table():
    rows = []
    # 1. SLPS strings (real RAM addresses)
    where = json.loads(EXE_MAP.read_text(encoding="utf-8"))
    for _, e in insert.entries():
        rows.append((e["id"], f"{where[e['id']]:X}"))
    # 2. MSB script strings (synthetic unique hex IDs >= 0x01000000)
    msb_ids = {}
    nxt = 0x01000000
    for name, _, items in insert.scripts():
        for e in items:
            msb_ids[e["id"]] = f"{nxt:X}"
            rows.append((e["id"], f"{nxt:X}"))
            nxt += 1
    STRINGS.parent.mkdir(parents=True, exist_ok=True)
    STRINGS.write_text("".join(f"{i}\t{a}\n" for i, a in rows), encoding="utf-8", newline="\n")
    COVER.mkdir(parents=True, exist_ok=True)
    (COVER / "strings.tsv").write_text(STRINGS.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    print(f"wrote {STRINGS.relative_to(ROOT).as_posix()} ({len(rows)} strings)")
    return msb_ids


def waits(s):
    i = n = 0
    while i < len(s):
        c = s[i]
        n += c in (3, 4)
        lead = 0x81 <= c <= 0x9F or 0xE0 <= c <= 0xFC
        i += 2 if lead or c in (1, 6) else 3 if c == 2 else 1
    return n


def script_blocks(msb_ids, per_block=60):
    """Split all MSB strings that contain text into fast coverage blocks."""
    items = []
    for name, disc_path, entries in insert.scripts():
        patched = ROOT / "work/disc/patched/megaseed_en" / disc_path
        data = (patched if patched.is_file() else insert.TREE / disc_path).read_bytes()
        bodies = [i.body[:-1] if i.body.endswith(b"\0") else i.body for i in msb.parse(data) if i.op == msb.TEXT]
        for e, raw in zip(entries, bodies):
            if not raw or not e.get("en"):
                continue
            s = raw if raw[-1:] in (b"\x03", WAIT) else raw + WAIT
            # Ensure every string starts clean and ends in a wait code
            items.append((msb_ids[e["id"]], s))
    blocks = [items[i:i + per_block] for i in range(0, len(items), per_block)]
    return blocks


def slps_blocks(per_block=55):
    """Split all non-debug, non-memcard_title translated SLPS strings into fast coverage blocks."""
    where = json.loads(EXE_MAP.read_text(encoding="utf-8"))
    exe_data = (ROOT / "work/disc/patched/megaseed_en/SLPS_009.25").read_bytes()
    items = []
    for _, e in insert.entries():
        if e["box"].startswith("debug_") or e["box"] == "memcard_title" or not e.get("en"):
            continue
        addr = where[e["id"]]
        off = addr - insert.BASE
        end = exe_data.index(b"\0", off)
        raw = exe_data[off:end]
        if not raw:
            continue
        s = raw if raw[-1:] in (b"\x03", WAIT) else raw + WAIT
        items.append((f"{addr:X}", s))
    return [items[i:i + per_block] for i in range(0, len(items), per_block)]


def run_block(k, block, prefix="msb_b"):
    out = COVER / f"{prefix}{k:02d}"
    out.mkdir(parents=True, exist_ok=True)
    chunks, ids, cur = [], [], b""
    for hex_id, s in block:
        part = b"\x05\x01\x0f" + s
        if len(part) >= CHUNK_BYTES:
            return k, 1, f"{hex_id} exceeds buffer"
        if len(cur) + len(part) >= CHUNK_BYTES:
            chunks.append(cur)
            cur = b""
        cur += part
        n = waits(s)
        ids += [hex_id] * max(n, 1)
    if cur:
        chunks.append(cur)
    lua = COVER / f"{prefix}{k:02d}_items.lua"
    lua.write_text("CHUNKS = {\n" + "".join(f'"{c.hex()}",\n' for c in chunks) + "}\nIDS = {\n" +
                   "".join(f'"{i}",\n' for i in ids) + "}\n", encoding="utf-8", newline="\n")
    frames = 6000 + 80 * len(ids)
    r = subprocess.run([sys.executable, "-X", "utf8", EMU, "build/megaseed_en.cue", "--out", str(out),
                        "--debugger", "--script", str(lua), "--script", "tools/debug/warp.lua",
                        "--script", "tools/debug/cover_all.lua", "--var", "SCENE='s2'",
                        "--frames", str(frames)],
                       cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    log = (out / "log.txt").read_text(errors="replace") if (out / "log.txt").is_file() else ""
    ok = f"COVERED {len(ids)}" in log
    return k, 0 if (ok and r.returncode == 0) else 1, f"covered={log.count('TEXT ')}/{len(ids)} rc={r.returncode}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--only-table", action="store_true")
    ap.add_argument("--limit", type=int, help="run only the first N blocks")
    ap.add_argument("--slps-only", action="store_true", help="sweep only SLPS strings")
    a = ap.parse_args()
    msb_ids = build_table()
    if a.only_table:
        return 0
    bad = 0
    if not a.slps_only:
        blocks = script_blocks(msb_ids)
        if a.limit:
            blocks = blocks[:a.limit]
        print(f"running {len(blocks)} MSB coverage blocks...", flush=True)
        with ThreadPoolExecutor(a.jobs) as pool:
            for k, code, msg in pool.map(lambda p: run_block(p[0], p[1], "msb_b"), enumerate(blocks, 1)):
                print(f"msb {k:02d}/{len(blocks)}: {'ok' if code == 0 else 'FAIL'} ({msg})", flush=True)
                bad |= code
    sblocks = slps_blocks()
    print(f"running {len(sblocks)} SLPS coverage blocks...", flush=True)
    with ThreadPoolExecutor(a.jobs) as pool:
        for k, code, msg in pool.map(lambda p: run_block(p[0], p[1], "slps_b"), enumerate(sblocks, 1)):
            print(f"slps {k:02d}/{len(sblocks)}: {'ok' if code == 0 else 'FAIL'} ({msg})", flush=True)
            bad |= code
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
