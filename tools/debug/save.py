"""Edit a game-written memory card: put a slot's progress at any step of the flow table.

    python -X utf8 tools/debug/save.py BASE.mcd --step 100 --out work/saves/s100.mcd [--slot 1]

BASE.mcd must hold a save the game wrote (make one with tools/debug/make_save.lua). Loading the edited slot continues
at --step. The block has no checksum of the game's own that loading checks (proven by scene_states.py --sav-cases).
Layout (docs/re/saves.md): slot n (from 0) is 0x118 bytes; +0 of 0x20C + n * 0x118 is the step the save was made at.
"""
import argparse
import struct
import sys
from pathlib import Path

BLOCK = 8192
STEP_AT, SLOT = 0x20C, 0x118


def find_block(card):
    """Offset of the game's save block: the directory frame naming SLPS-00925."""
    for i in range(1, 16):
        frame = card[128 * i:128 * (i + 1)]
        if b"SLPS-00925" in frame and frame[0] == 0x51:
            return i * BLOCK
    sys.exit("no SLPS-00925 save on this card")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base")
    ap.add_argument("--step", type=int, required=True)
    ap.add_argument("--slot", type=int, default=1, help="1-7, as listed in the load menu")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    card = bytearray(Path(a.base).read_bytes())
    at = find_block(card) + STEP_AT + (a.slot - 1) * SLOT
    was = struct.unpack_from("<I", card, at)[0]
    struct.pack_into("<I", card, at, a.step - 1)  # the load adds one: a save step is followed by the next step
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_bytes(card)
    print(f"{a.out}: slot {a.slot} step {was} -> {a.step - 1} (loads at {a.step})")


if __name__ == "__main__":
    main()
