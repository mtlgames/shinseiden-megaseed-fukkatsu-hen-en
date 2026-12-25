# Program: `SLPS_009.25`

591,872 bytes, loads at 80010000, entry 8001FA44, gp 8009F1D8, not compressed. RAM address = file offset + 0x8000F800.
No code overlays seen. `tools/re_dis.py` writes the annotated listing to `work/re/slps.dis`.

## Text ranges (file offsets)
Audited in phase 4 by scanning Shift-JIS, pointer tables, `$gp`-relative accesses, and code `lui`/`addiu` refs;
every entry is extracted in `script/slps/*.json` and proven referenced by at least one pointer slot or code instruction.
Which screen shows each is still a **guess** until the marker build (phase 5).

| Offsets | Text |
|---|---|
| 0x02800-0x02832 | "%sをフォアグラウンドで読み込み中" (debug loader message) |
| 0x02DF4-0x02E18 | " 攻撃力 %3d  消費BP %2d", マシンスーツ |
| 0x069F0-0x06A34 | options labels (モノラル, ステレオ, リスタート, カーソル, 音声切替, 文字速度) |
| 0x06A94-0x06D29 | battle, macro-error, and map-info messages (0x06C28-0x06C3B is 5 code pointers) |
| 0x07808-0x07810 | `--------` placeholder |
| 0x07814-0x07F54 | attack names |
| 0x07F58-0x0806A | unit names |
| 0x08BD8-0x08C21 | Meysarth's game-over line |
| 0x08C44-0x08C71 | title menu (ニューゲーム, データロード, コンティニュー) |
| 0x08CB8-0x08CFC | save/load menu labels (0x08CC4 copied inline via `lwl`/`lwr` at 800447A0) |
| 0x08D00-0x08EC6, 0x0E42C-0x0E653, 0x0E6A4-0x0E8EE, 0x0ED54-0x0EE28 | leftover debug menus and lists |
| 0x739E0-0x739F6 | " 攻撃力 000  消費BP 00" template |
| 0x73CB4-0x73CC0, 0x73D24-0x73D32 | confirm prompts (ターン終了？, 終了しますか？) |
| 0x76384-0x763D4, 0x76420-0x7655E, 0x77268-0x7736A | save prompts and memory-card messages |
| 0x765FC-0x7660F | `         HP      BP` status header |
| 0x7706C-0x7707C | save title 神聖伝メガシード (after `SC\x11\x01` at 0x77068; copied as 0x200-byte header) |
| 0x8F9FC-0x8FA70 | `.sdata`: battle commands (終了..移動) and unit forms (素体..究極) |
| 0x90258-0x9029C, 0x902AC-0x902B8 | `.sdata`: options values and yes/no |
| 0x902D0-0x9039F | `.sdata`: effect types, character names (未定義..ユウキ), movement types (空陸, 空, 水, 陸) |
| 0x903E4-0x9043C | `.sdata`: yes/no, 後半/前半, short save/room labels (0x90410/0x90418 copied inline via `lw`/`lh`/`lb` at 80044920/80044940) |
| 0x90450-0x904A0, 0x905B4-0x90602, 0x90624-0x90659 | `.sdata`: debug labels, ＯＮ/ＯＦＦ, effect names, short chapter labels |

## Pointers
Plain 32-bit RAM addresses, either in tables (0x8C44 from file 0x7634C, 0x8D00 from 0x76594, 0xEDE4 from 0x76D24, 0x6AB0
from 0x73D04, 0x8F9FC from 0x739C8, 0x90384 from 0x75A34, etc.) or built in code with `lui`/`addiu`. Every entry's
pointer slots and code refs are recorded in `script/slps/*.json`. Four strings use inline word copies (`lwl`/`lwr` or
`lw`/`lh`/`lb`) rather than string pointers: 0x08CC4, 0x7706C (header block from 0x77068), 0x90410, 0x90418.
Note: `0x0EE95` is the kinsoku line-break table (`。，．ー－）」`), not text. `0x7E8AF` is non-text bytes in library data.

## Free space
- **Not free:** 80010000-80012000. It is 8 KB of zeros in the file, but it is the save-data buffer (80043D28, 80044304 and
  the memory-card code write to it). Do not put code or text there.
- 80086960: 264 zero bytes, unchanged in one RAM dump. Guess: unused.
- **Used:** the program is made longer. Start-up clears 8009FF28-800CD950 only, and the heap started at 800CD950
  (constants at 8001E658 and 8001E664, and the `lui`/`addiu` at 8001FA94); new code and text follow 800CD950 and the heap
  moves up. Verified on the marker build; sizes and the stack trade in [engine.md](engine.md) §Memory. Original heap:
  1,189,520 bytes, ends at 801EFFE0 (verified, RAM dump).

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
