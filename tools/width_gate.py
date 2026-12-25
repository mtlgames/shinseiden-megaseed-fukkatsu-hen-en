"""Width gate: every text group has a measured box with a shot, and every line fits its box in pixels.

    python -X utf8 tools/width_gate.py             # the gate alone (a few seconds)
    python -X utf8 tools/width_gate.py --marker    # also build the marker disc and boot it (phase 5's check)

Boxes: docs/boxes.tsv (the skill's scripts/boxes.py reads it too; line_max is in pixels here). Shots:
tools/debug/box_shots.py. The groups in SKIPPED are left out, each with its reason.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import entext
import insert
import tbl
from skill import SCRIPTS

BOXES = ROOT / "docs/boxes.tsv"
TEXT = ROOT / "work/qa/TEXT.tsv"
HUD_ROW, BRACKETS = 128, 18     # "name (terrain)": the space and the brackets are fixed 6 px letters
EXE_BASE = 0x8000F800           # RAM address of the program file's first byte
NAME_PTRS, NAME_COUNT, TYPE_PTRS = 0x75A30, 45, 0x75AE4     # its pointers to unit names and movement types
SKIPPED = {
    # docs/decisions.md D10, docs/re/exe.md
    "debug_log": "the developers' loading message",
    "debug_menu": "the developers' debug menus, behind a hidden button code",
    "debug_list": "the developers' debug menus, behind a hidden button code",
    "debug_map": "map info, switched on in the debug menu",
    "memcard_title": "drawn by the console, not the game: tools/insert.py checks its length",
}


def jp_px(text):
    """Width of the longest Japanese line: 12 px a character, 6 for ASCII, as the original draws them."""
    text = re.sub(r"%(\d*)[a-zA-Z]", lambda m: "0" * int(m[1] or 1), text)
    lines = [0]
    for name, raw in entext.tokens(text):
        if name in ("nl", "br"):
            lines.append(0)
        elif name is None:
            lines[-1] += 6 if ord(raw) < 0x7F else 12
    return max(lines)


def en_px(text):
    """Width of the longest English line, numbers at their widest."""
    return max(entext.line_px(re.sub(r"%(\d*)[a-zA-Z]", lambda m: "4" * int(m[1] or 1), text)))


def hud_pairs():
    """{(file offset of a name's pointer, of a movement type's pointer)}: the pairs a battle can show.

    The program's unit table (80020DB8: unit at byte 0, type at 13) and form table (800217A8: unit at 0, type at 11).
    """
    exe = (insert.TREE / insert.EXE_PATH).read_bytes()
    out = set()
    for ram, size, at in ((0x8001786C, 0x20, 13), (0x80017ECC, 0x1C, 11)):
        row = ram - EXE_BASE
        while exe[row] != 0xFF:
            if exe[row] < NAME_COUNT:
                out.add((NAME_PTRS + 4 * exe[row], TYPE_PTRS + 4 * exe[row + at]))
            row += size
    return out


def plain(text):
    text = re.sub(r"\{(nl|br)\}", "\\\\n", text)
    return tbl.TOKEN.sub("", text).replace("\t", " ")


def strings():
    """[(id, group, jp, English with the line breaks the build puts in)]"""
    for name, _, items in insert.scripts():
        laid, _ = insert.lay_out(name, {n: e["en"] for n, e in enumerate(items) if e["en"]})
        for n, e in enumerate(items):
            yield e["id"], e["box"], e["jp"], laid.get(n, "")
    for _, e in insert.entries():
        en = e["en"]
        if en and e["box"] in entext.WRAPPED:
            en = entext.Page(*entext.WRAPPED[e["box"]]).add(en)
        yield e["id"], e["box"], e["jp"], en


def boxes():
    out = {}
    for line in BOXES.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            group, wrap, px, shot, note = line.split("\t")
            out[group] = int(px)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--marker", action="store_true")
    a = ap.parse_args()
    limits, bad, rows, counts = boxes(), [], [], {}
    for ident, group, jp, en in strings():
        counts[group] = counts.get(group, 0) + 1
        if group in SKIPPED:
            continue
        rows.append("\t".join((ident, group, plain(jp), plain(en))))
        limit = limits.get(group)
        if limit is None:
            continue    # boxes.py reports it
        # the original breaks its own lines at the box's edge: 240, 8 px past where English stops
        if jp_px(jp) > limit and group not in entext.WRAPPED:
            bad.append(f"{ident}: the Japanese is {jp_px(jp)} px, {group} is measured as {limit}")
        if en and en_px(en) > limit:
            bad.append(f"{ident}: {en_px(en)} px, {group} holds {limit}")
    for name, _, items in insert.scripts():
        for numbers, shown, _ in insert.lay_pages(name, {n: e["en"] for n, e in enumerate(items) if e["en"]}):
            group = items[numbers[0]]["box"]
            limit = limits.get(group)
            if limit is None or group in SKIPPED or group not in entext.WRAPPED:
                continue
            for part in re.split(r"\{(?:page|clear)\}", "".join(shown)):
                # Measure drawn ink: trailing spaces at the end of a line or before {br}/{nl} do not push ink past the edge
                lines = [re.sub(r" +$", "", tbl.TOKEN.sub("", ln)) for ln in re.split(r"\{(?:nl|br)\}", part)]
                px = max(en_px(ln) for ln in lines)
                if px > limit:
                    span = items[numbers[0]]["id"] + (f"..{items[numbers[-1]]['id'].split(':')[1]}" if len(numbers) > 1 else "")
                    bad.append(f"{span}: {px} px across shared page, {group} holds {limit}")
    said = {int(at, 16): e["en"].replace("{end}", "") for _, e in insert.entries() if e["en"] for at in e["ptrs"]}
    for row in {f"{said[a]}|{said[b]}" for a, b in hud_pairs() if a in said and b in said}:
        px = en_px(row.replace("|", "")) + BRACKETS
        if px > HUD_ROW:
            bad.append(f"{row}: the name and movement type take {px} px of one {HUD_ROW} px row")
    TEXT.parent.mkdir(parents=True, exist_ok=True)
    TEXT.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(bad[:40]))
    print(f"{len(rows)} strings in {len(limits)} boxes, {len(bad)} too wide")
    for group in SKIPPED:
        print(f"left out: {group}, {counts.pop(group, 0)} strings ({SKIPPED[group]})")

    def run(*cmd):
        return subprocess.run([sys.executable, "-X", "utf8", *map(str, cmd)], cwd=ROOT,
                              stdin=subprocess.DEVNULL).returncode

    failed = bool(bad) | bool(run(Path(SCRIPTS) / "boxes.py", TEXT, BOXES))
    if a.marker and not failed:
        failed = bool(run("tools/build.py", "--marker")) or bool(
            run(Path(SCRIPTS) / "emu.py", "build/megaseed_marker.cue", "--out", "work/qa/marker_smoke",
                "--route", "tools/routes/boot.txt", "--smoke"))
    print("FAILED" if failed else "width gate ok")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
