# Program: `SLPS_009.25`

591,872 bytes, loads at 80010000, entry 8001FA44, gp 8009F1D8, not compressed. RAM address = file offset + 0x8000F800.
No code overlays seen. `tools/re_dis.py` writes the annotated listing to `work/re/slps.dis`.

## Text ranges (file offsets)
Found by scanning for Shift-JIS and by reference; strings of 2-3 characters may be missing, so phase 4 must also walk the
pointer tables. Verified only in that they decode; which screen shows each is a **guess** until the marker build.

| Offsets | Text |
|---|---|
| 0x2800-0x2E20 | "%s: loading in the foreground" (looks like a debug message), weapon stats line, マシンスーツ |
| 0x69F0-0x6A2C | options |
| 0x6A94-0x6D1C | battle and map messages |
| 0x7808-0x7F44 | attack names |
| 0x7F58-0x805C | unit names |
| 0x8BD8 | Meysarth's game-over line |
| 0x8C44-0x8D00 | title and save menu |
| 0x8D00-0x8F1C, 0xE468-0xEE20 | debug menus and lists |
| 0x739E0, 0x73CB4, 0x73D24, 0x76384-0x765FC, 0x77268-0x77340 | menu and memory-card messages |
| 0x7706B | save title 神聖伝メガシード (shown by the console's card manager) |
| 0x90468 | ＯＮ |

## Pointers
Plain 32-bit RAM addresses, either in tables (0x8C44 from file 0x7634C, 0x8D00 from 0x76594, 0xEDE4 from 0x76D24, 0x6AB0
from 0x73D04) or built in code with `lui`/`addiu`. The code-built ones are commented in `work/re/slps.dis`. Disassembly.

## Free space
- **Not free:** 80010000-80012000. It is 8 KB of zeros in the file, but it is the save-data buffer (80043D28, 80044304 and
  the memory-card code write to it). Do not put code or text there.
- 80086960: 264 zero bytes, unchanged in one RAM dump. Guess: unused.
- **Plan for more:** make the program longer. Start-up clears 8009FF28-800CD950 only, and the heap starts at 800CD950
  (constants at 8001E658 and 8001E664, and the `lui`/`addiu` at 8001FA94). New code and text can follow 800CD950 if all
  three move up by the same amount. Heap: 1,189,520 bytes, ends at 801EFFE0 (verified, RAM dump). Untested: phase 5.

## Leftover debug menus
In battle, the main loop 8002E704 asks 80065FBC whether the last logged buttons match a code (table 80086BB4: id, pointer
to a byte string). Disassembly; not yet opened in the emulator.

| Id | Opens | Log bytes |
|---|---|---|
| 0x41 | 8005448C, not identified | 0F 0D 05 05 04 01 |
| 0x42 | 800455E0: debug list (scenario start, attack viewer, ユウキ cannot die, no BP loss, sound tests...) | 17 16 14 11 12 13 1F 1F 1D 1D |
| 0x43 | 80045EFC, not identified | 1C 12 11 20 16 |
| 0x44 | 800464C0: test lists | 19 14 13 1E 17 |

The log is a ring of 0x5A entries of 12 bytes at 800BF4A8, index at 800A0172. Which button each byte stands for is not
worked out; a debug script can instead force the result of 80065FBC. Phase 2 did not need them: it writes the main
loop's step index (8001FEEC, table of steps at 80012034), see [saves.md](saves.md).
