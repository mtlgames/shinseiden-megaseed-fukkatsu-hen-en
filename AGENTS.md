# Shinseiden Megaseed: Fukkatsu-hen (PS1) English translation

Skill: translate-retro-game (Claude Code: plugin, enabled in .claude/settings.json; other agents: `<SKILL_DIR>/SKILL.md`). Read it before ROM, text or QA work.

## Commands (run from repo root, in a POSIX shell)
Set first:

    export SKILL="$(python tools/skill.py)"

- Hooks:    `git config core.hooksPath tools/hooks` (once per clone)
- Build:    `python -X utf8 tools/build.py` -> `build/megaseed_en.cue` + `.bin` (checks the dump against `rom.sha1` first; `--identity`: pack without edits and compare with the dump; changed files go in `edits()`, never into `work/disc/tree`)
- Check:    `python -X utf8 tools/check.py` (tests + lint; the pre-commit hook runs this)
- Widths:   `python -X utf8 tools/width_gate.py` (every line against `docs/boxes.tsv`, in pixels; `--marker` also builds and boots `build/megaseed_marker.cue`, where each string shows its id; reshoot the boxes: `tools/debug/box_shots.py`)
- Smoke:    `python -X utf8 "$SKILL/scripts/emu.py" build/megaseed_en.cue --out work/qa/smoke --route tools/routes/boot.txt --smoke` (original disc: `python -X utf8 tools/doctor_check.py`)
- Warp:     `python -X utf8 tools/debug/try_warp.py 100 [--rom build/megaseed_en.cue]` (step list: `tools/debug/scenes.tsv`; never ask the user to play to a scene). Any string: `tools/debug/view.py MEGA05_1:0-9`. Edited save: `tools/debug/save.py`. All of it: `tools/debug/check_debug.py`
- Human QA: `python -X utf8 "$SKILL/scripts/humanqa.py" serve --orca --rom build/megaseed_en.cue --play-arg=--strings=build/strings.tsv --play-arg=--hook=tools/debug/human_hook.lua --play-arg=--text-convert=tools/debug/human_text.py:convert` (first `tools/qa_cover.py --only-table`, which writes `strings.tsv`)
- Release:  `python -X utf8 tools/release.py --version X.Y` (patch + verify; written in phase 9; never publish without the user)
- Clean:    `python -X utf8 "$(python tools/skill.py)/scripts/clean.py"` (lists rebuildable/downloadable files; `--yes` deletes)

## Paths
- Original disc: `rom/Shinseiden Megaseed - Fukkatsu-hen (Japan).cue` + `.bin` (gitignored; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`). Unpacked tree: `work/disc/tree`, layout `work/disc/layout.xml` (`tools/build.py` makes both).
- Emulator: this repo's own copy in `tools/pcsx/` (PCSX-Redux QA fork qa-3, https://github.com/mtlgames/pcsx-redux/releases/tag/qa-3), BIOS `tools/bios/scph5500.bin`. Other tools: mkpsxiso v2.30, armips v0.11.0, xdelta3 v3.1.0. All gitignored; restore with `python -X utf8 "$SKILL/scripts/fetch_emu.py" pcsx|psx-bios|mkpsxiso|armips|xdelta3 [--version V]`.
- Savestates: `work/states/`. Proof shots: `work/qa/shots/`; `docs/screenshots/` holds only the 4 project-page images.
- Text: `script/` (from phase 4). Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and their licences: `docs/fonts.md`.

## Rulings
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: dispatch the agent types (translator, reviewer, visual-qa, playtester, graphics) shipped by the plugin as `translate-retro-game:<type>` (Claude Code), `.codex/agents/` (Codex) or `.opencode/agents/` (opencode), never general-purpose: their short tool list cuts each agent's start-up context from ~43k to ~9k tokens.
- The user's decisions, with the options and reasons: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce in the emulator, fix, commit with `Fixes #N`, and update `docs/status.md`.
- The game confirms with circle. The title menu is Continue, Load, New Game: New Game is two downs, then circle.

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
