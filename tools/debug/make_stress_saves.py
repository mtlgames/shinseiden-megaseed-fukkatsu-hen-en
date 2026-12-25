"""Build stress-test memory cards from a game-written base (work/qa/save/memcard1.mcd).

    python -X utf8 tools/debug/make_stress_saves.py

Writes work/saves/stress_full7.mcd: all 7 slots filled, spanning From Start through the latest chapter/part,
with max play time (99:59:59) to stress the save/load list's 40-byte row buffer and box width.
"""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "tools/debug"))
import save

BASE = ROOT / "work/qa/save/memcard1.mcd"
OUT = ROOT / "work/saves/stress_full7.mcd"
# (step_saved_at, play_frames): slot 1..7
SLOTS = [
    (0, 0),
    (8, 1 * 3600 * 60 + 23 * 60 * 60 + 45 * 60),        # Chapter 1 Part 1, 01:23:45
    (21, 9 * 3600 * 60 + 59 * 60 * 60 + 59 * 60),       # Chapter 2, 09:59:59
    (52, 12 * 3600 * 60 + 34 * 60 * 60 + 56 * 60),      # Chapter 4, 12:34:56
    (120, 44 * 3600 * 60 + 44 * 60 * 60 + 44 * 60),     # Chapter 10, 44:44:44
    (157, 88 * 3600 * 60 + 58 * 60 * 60 + 58 * 60),     # Chapter 14 Part 2, 88:58:58
    (244, 99 * 3600 * 60 + 59 * 60 * 60 + 59 * 60),     # Latest save step, 99:59:59
]
TIME_OFF = 0x258 - save.STEP_AT  # 0x4C inside each 0x118-byte slot (lw $v1, 0x258($at) at 80044810)


def main():
    if not BASE.is_file():
        sys.exit(f"missing base card {BASE}: run tools/debug/check_debug.py or make_save.lua first")
    card = bytearray(BASE.read_bytes())
    blk = save.find_block(card)
    src = bytes(card[blk + save.STEP_AT:blk + save.STEP_AT + save.SLOT])
    for i, (step, frames) in enumerate(SLOTS):
        at = blk + save.STEP_AT + i * save.SLOT
        card[at:at + save.SLOT] = src
        struct.pack_into("<I", card, at, step)
        struct.pack_into("<I", card, at + TIME_OFF, frames)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(card)
    print(f"wrote {OUT.relative_to(ROOT).as_posix()} ({len(SLOTS)} slots)")


if __name__ == "__main__":
    main()
