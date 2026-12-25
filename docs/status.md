# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 6. Translate, not started (phase 5 passed 2026-12-25). Last build: `build/megaseed_en.cue` has the English engine and no English text yet; it boots, and three scenes compared with the original look the same.
- **Done:**
  - Phase 0: tools fetched, hooks, `tools/build.py`, `tools/check.py`, emulator self-check (boot, input, Lua).
  - Phase 1: text, scripts, program and graphics mapped in `docs/re/`. English already draws in the game's own box with no code change (6 px per letter, 40 columns, wraps mid-word). `tools/msb.py` and `tools/lzss.py` read and rewrite the scripts and pictures; `tools/check.py` tests both.
  - Phase 2: the debug tool. `tools/debug/check_debug.py` regenerates all 291 scenes (every flow-table step, 40 battles with their maps, 8 battle menus), checks an edited save loads, and the string viewer (`view.py`). See `docs/re/saves.md`. States and proof shots: `work/states/jp/`.
  - Phase 3: identity build check set to `python -X utf8 tools/build.py --identity` (byte-identical to the dump in ~2.5 s) and kept in `tests/test_identity.py` so `tools/check.py` runs it on every commit.
  - Phase 4: extraction complete via `tools/extract.py` and `tools/tbl.py`. Built `tbl/jp.tbl` (1,226 glyphs, 10 control codes) and `tbl/en.tbl` (95 ASCII glyphs, 10 control codes), extracted all 122 `.MSB` scripts (`script/macro/*.json`, 6,149 strings, 202,767 bytes) and 13 `SLPS_009.25` groups (`script/slps/*.json`, 395 strings, 5,651 bytes, including newly discovered `.sdata` ranges at `0x8F9FC` and `0x90258`–`0x90659` plus `0x02DF4`–`0x02E18` and `0x08C44`). Zero `[XX]` escapes, zero uncovered gaps, zero mid-string pointers, and every SLPS entry has at least one pointer or code reference. Roundtrip and coverage verified by `tools/extract.py --check` and `tests/test_extract.py`.
  - Phase 5: the English engine (`asm/engine.asm`, notes in `docs/re/engine.md`): proportional letters, line breaks at words put in by the build, menus sized by pixels. `tools/insert.py` puts text into the scripts and the program; `tools/build.py --marker` makes the disc where every string shows its id. 25 text groups are measured with a shot each (`docs/boxes.tsv`, `tools/width_gate.py`, `tools/debug/box_shots.py`). All 297 scenes load on the marker disc; the least free heap is 5,036 bytes (battle 14; the original gets down to 732 in battle 29) and the stack uses at most 8,880 of its 48,928 bytes (`tools/debug/heap.py`).
- **Next:** phase 6: translate. Set up `tools/batches.py` and the glossary, write the English into the `en` fields of `script/`, redraw the graphics-text rows of `docs/re/graphics.md`.
  - Script strings need no `{br}`: `tools/entext.py` breaks the lines. Keep the other codes. A dialogue page holds the name and 3 rows; on a longer one the build adds a `{pause}` before it scrolls.
  - Several strings often share one page or even one line: the translator has to see them together, and a space between two strings has to be in one of them.
  - Fixed byte limits, checked by the build: 0x08CC4 (11 letters), 0x90410 and 0x90418 (5 letters each), the weapon line (24 bytes with its numbers), a status line (16), a save's row and the save list's title (40).
  - `check_debug.py --rom build/megaseed_en.cue` regenerates the states on the build. `warp.lua` patches two calls at 800438EC/8004390C and fails loudly if the program moved them.
  - Not reached by any scene yet: the in-battle suspend save and title "Continue", game over (its line was shown through the viewer), victory and level-up results, the debug menus. Phase 8 needs the first four.
- **Still to check:** the movies (any narration? which file is which), the save's name in the console's memory card screen, tiny signs on MAP06/07 (`docs/re/graphics.md`, `docs/re/scripts.md`).
- **Emulator facts:** the self-check needs `--frames 2400` (Start does nothing at the logo). Title up by frame 1500, opening movie from about 5400. New Game's movies run until about frame 10600; the first dialogue is up at 11900.
- **Check commands:** the harness may start a check with an invalid stdin handle, so a phase's `check` goes through a repo script that passes `stdin=subprocess.DEVNULL` (as `tools/doctor_check.py` does), never a skill script directly. Don't run `tools/check.py` while `doctor_check.py` runs: the doctor briefly plants a failing test in `tests/`.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking.
  - The developers' debug menus (158 strings, opened by a hidden button code) stay Japanese unless you want them in English (`docs/decisions.md` D10).
  - Keyboard input in the emulator's window was not tried by hand; scripted input works. To check: run `tools/pcsx/pcsx-redux.exe`, load the disc, press Enter (Start) at the title.
