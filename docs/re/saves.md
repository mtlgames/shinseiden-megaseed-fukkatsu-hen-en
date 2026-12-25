# Flow table and saves

## Flow table: the whole game is one list of steps
4 bytes per step at 80012034 (two s16: type, parameter), current index in the word at 800A0258, loop in 8001FEEC.
**Verified (emu)**: writing the index jumps there (243 scenes regenerate, `tools/debug/scenes.tsv`).

| Type | Step | Parameter |
|---|---|---|
| 0 | title and its menu | - |
| 2 | event script | resource id (1200 on) |
| 3 | eyecatch picture `eyecha\ai_NN` | NN |
| 4 | status screen (GP spending) | |
| 5 | save screen | |
| 6 | chapter card `sys\title\st_NN.chr` | NN |
| 7 | battle | battle number |
| 8 | next-episode preview `anime\y\yokokuNN.ani` | NN |
| 9 | endings and credits | 1, 2 |
| -1 / -2 | back to the start / end of the table | |

- A battle's map and units are loaded by the event scripts just before it: jumping straight to a type-7 step draws
  units on black. **Verified (emu)**.
- New Game plays movies 0 and 1 (`8005D17C`, called at 800438EC and 8004390C); no button skips them.

## Memory card save
Block named `SLPS-00925` in the directory, built in the 8 KB buffer at 80010000. Offsets from the block start:

| Offset | What | State |
|---|---|---|
| 0x200 | data version (must match 8009FBF4) | disassembly |
| 0x20C + n * 0x118 | slot n (0-6): the step the save was made at; loading continues at step + 1 | verified (emu) |
| 0x214 + n * 0x118 | slot n: names, flags (800C3170, 800CCBC8, 800C5F18) | disassembly |
| 0xACC on | the in-battle suspend save (title menu "Continue"), party records of 0x24 bytes at 0xAD8 | disassembly |

No checksum stops an edited step from loading (**verified (emu)**: `tools/debug/save.py`, `check_debug.py`).
The title menu is Continue (suspend save), Load, New Game. Load: the slot list takes about 900 frames to appear; the
"load this?" box starts on No.
