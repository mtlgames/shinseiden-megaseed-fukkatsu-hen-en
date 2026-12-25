"""Write tools/debug/scenes.tsv: one scene per step of the game's flow table (80012034 in SLPS_009.25).

    python -X utf8 tools/debug/gen_scenes.py

Columns: s<index>, the flag warp.lua sets once the game is at that step, frames to run, then a comment with what the
step is. warp.lua jumps at frame 2350.
"""
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXE = ROOT / "work/disc/tree/SLPS_009.25"
BASE = 0x8000F800  # RAM address = file offset + BASE
TABLE, END = 0x80012034, 0x8001247C
MARK = 0x8000D000  # warp.lua writes the step index here when the game is at it
BATTLE_FRAMES = 90000  # a cap: warp.lua ends a battle scene 900 frames after the battle starts
MENUS = ["conditions", "status", "endturn", "options", "command", "attack", "textspeed", "voice", "cursor",
         "transform", "terrain", "toofar", "enemyturn", "save"]
# type: (what the step is, frames to run)
KINDS = {0: ("title", 3900), 2: ("event script", 3900), 3: ("eyecatch", 2420), 4: ("status screen", 3900),
         5: ("save screen", 3900), 6: ("chapter card", 2750), 7: ("battle", 3900), 8: ("next-episode preview", 3900),
         9: ("ending", 3900)}


def steps():
    """[(index, type, param)] for every real step; -1 rows restart the game and -2 ends the table."""
    d = EXE.read_bytes()
    out = []
    for i in range((END - TABLE) // 4):
        kind, param = struct.unpack_from("<hh", d, TABLE - BASE + 4 * i)
        if kind == -2:
            break
        if kind != -1:
            out.append((i, kind, param))
    return out


def main():
    rows = ["# scene\tflag\tframes\t# step (made by tools/debug/gen_scenes.py)"]
    table = steps()
    for i, kind, param in table:
        if i == 0:
            continue  # the title is where the warp starts; tools/routes/boot.txt covers it
        name, frames = KINDS[kind]
        rows.append(f"s{i}\t0x{MARK:08X}=0x{i:02X}\t{frames}\t# {name} {param}")
    # Battles again, played into: the map and units come from the event scripts just before (warp.lua "b<n>_<from>").
    for at, (i, kind, param) in enumerate(table):
        if kind != 7:
            continue
        first = at
        while first and table[first - 1][1] == 2:
            first -= 1
        if first == at:
            continue  # no script before it: the s<n> scene is all there is
        rows.append(f"b{i}_{table[first][0]}\t0x{MARK:08X}=0x{i:02X}\t{BATTLE_FRAMES}\t# battle {param}, map drawn")
    # The battle menus, opened in the first battle (names in warp.lua's MENUS).
    first_battle = next(r.split("\t") for r in rows if r.startswith("b"))
    for menu in MENUS:
        rows.append(f"m_{menu}_{first_battle[0]}\t{first_battle[1]}\t{BATTLE_FRAMES}\t# battle menu")
    (ROOT / "tools/debug/scenes.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(rows) - 1} scenes")


if __name__ == "__main__":
    main()
