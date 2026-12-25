# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 4. Extract, not started (phase 3 passed 2026-12-25). Last build: no edits yet, `build/identity.bin` and `build/megaseed_en.bin` equal the dump.
- **Done:**
  - Phase 0: tools fetched, hooks, `tools/build.py`, `tools/check.py`, emulator self-check (boot, input, Lua).
  - Phase 1: text, scripts, program and graphics mapped in `docs/re/`. English already draws in the game's own box with no code change (6 px per letter, 40 columns, wraps mid-word). `tools/msb.py` and `tools/lzss.py` read and rewrite the scripts and pictures; `tools/check.py` tests both.
  - Phase 2: the debug tool. `tools/debug/check_debug.py` regenerates all 291 scenes (every flow-table step, 40 battles with their maps, 8 battle menus), checks an edited save loads, and the string viewer (`view.py`). See `docs/re/saves.md`. States and proof shots: `work/states/jp/`.
  - Phase 3: identity build check set to `python -X utf8 tools/build.py --identity` (byte-identical to the dump in ~2.5 s) and kept in `tests/test_identity.py` so `tools/check.py` runs it on every commit.
- **Next:** phase 4: extract text and scripts to the repo's text format (`script/`), with a roundtrip test (`encode(decode(bytes)) == bytes`) and full coverage of every text range. Set phase 4's `check` in `docs/status.json` to that roundtrip test command.
  - For phase 5 on: `check_debug.py --rom build/megaseed_en.cue` regenerates the states on the build. `warp.lua` patches two calls at 800438EC/8004390C and fails loudly if the program moved them.
  - Not reached by any scene yet: the in-battle suspend save and title "Continue", game over, victory and level-up results, the leftover debug menus. Add scenes when their text is translated (phase 8 needs them).
- **Still to check:** the movies (any narration? which file is which), free heap at the tightest scene, tiny signs on MAP06/07 (`docs/re/graphics.md`, `docs/re/scripts.md`).
- **Emulator facts:** the self-check needs `--frames 2400` (Start does nothing at the logo). Title up by frame 1500, opening movie from about 5400. New Game's movies run until about frame 10600; the first dialogue is up at 11900.
- **Check commands:** the harness may start a check with an invalid stdin handle, so a phase's `check` goes through a repo script that passes `stdin=subprocess.DEVNULL` (as `tools/doctor_check.py` does), never a skill script directly. Don't run `tools/check.py` while `doctor_check.py` runs: the doctor briefly plants a failing test in `tests/`.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking.
  - Keyboard input in the emulator's window was not tried by hand; scripted input works. To check: run `tools/pcsx/pcsx-redux.exe`, load the disc, press Enter (Start) at the title.
