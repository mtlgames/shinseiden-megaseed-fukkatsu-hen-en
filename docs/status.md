# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon, not started (phase 0 passed 2026-12-25). Last build: no edits yet, `build/megaseed_en.bin` equals the dump.
- **Done:**
  - Phase 0: tools fetched, hooks, `tools/build.py`, `tools/check.py`, emulator self-check (boot, input, Lua).
  - Ahead of phase 3: `python -X utf8 tools/build.py --identity` already gives a byte-identical disc. Phase 3 still needs it as its check.
- **Next:** phase 1. First facts from the disc:
  - One data track, 826 files. Program `SLPS_009.25` (591,872 bytes); no code overlay files seen by name.
  - `DATA/MACRO/**/*.MSB` (122 files) are the likely event scripts (guess, from the names; not opened yet).
  - Likely picture text to survey: `DATA/SYS` (`TITLE`, `EYECHA`, `LVLUP`), `DATA/PICTURE`, the 46 `.TIM` files, `DATA/ANIME/Y/YOKOKU*.ANI` (next-episode previews, by name), 3 movies in `STR/`.
  - The self-check needs `--frames 2400`: Start does nothing at frame 900 (Banpresto logo). The title is up by frame 1500 and gives way to the opening movie around frame 5400.
  - New Game plays a movie and the opening before any dialogue; circle presses did not skip them in one try.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking.
  - Keyboard input in the emulator's window was not tried by hand; scripted input works. To check: run `tools/pcsx/pcsx-redux.exe`, load the disc, press Enter (Start) at the title.
