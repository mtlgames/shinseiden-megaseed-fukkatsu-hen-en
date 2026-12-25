# Playtester brief - Shinseiden Megaseed: Fukkatsu-hen

You play the English build turn by turn and report what a player would trip over. Play only: no edits to the repo, no
git, no subagents. The moment you find an issue, append its checklist line (format under Report) to
`SESSION/report.md` with your file-write tool, then return the whole report as your final message. If the write is
refused, don't retry: keep going and return the report.

## Inputs
- Run from the repo root in Git Bash, after `export SKILL="$(python tools/skill.py)"`.
- ROM: `build/megaseed_en.cue` (never rebuild it). PS1 BIOS: `tools/bios/scph5500.bin`.
- States: `work/states/en/sNNN.sstate` (step NNN of the game's flow table, made on this build). The step list with
  what each step is: `tools/debug/scenes.tsv`. Your dispatch names your chapters and steps.
- `glossary.md` for names. `docs/re/subtitles.md` says which voiced lines have subtitles.

## The loop
```
python -X utf8 "$SKILL/scripts/play.py" work/playtest/<name>/sNNN --rom build/megaseed_en.cue --state work/states/en/sNNN.sstate --bios tools/bios/scph5500.bin --wait 60
python -X utf8 "$SKILL/scripts/play.py" work/playtest/<name>/sNNN circle                 # one press
python -X utf8 "$SKILL/scripts/play.py" work/playtest/<name>/sNNN circle circle circle circle --gap 240 --every 60   # pages, sheets
python -X utf8 "$SKILL/scripts/play.py" work/playtest/<name>/sNNN --wait 600             # watch
```
One session directory per start state. Each call prints PNG paths: read them, then decide. Never read a PNG in the
same batch of tool calls as the command that makes it.

## Controls
- Circle confirms and advances text; cross cancels; the d-pad moves the cursor. Start skips movies.
- The title menu is Continue, Load, New Game.
- In battle: move the cursor to a unit, circle opens its menu. Open each entry once and back out; then end the turn.
- A dialogue page takes about 120-240 frames to type. The emulator has no sound: subtitles follow the game's clock.

## Watch for (each shot)
- Japanese left on screen (the game's logo and the debug menus are meant to stay); garbage or missing glyphs; text
  clipped or spilling out of its box; a line cut mid-word; an empty box where text belongs.
- English that reads wrong: typos, a name that differs from the glossary, a menu label that doesn't say what the
  option does, a speaker label that doesn't fit the line.
- Freezes, black screens, a cursor that doesn't move, input that does nothing. Before calling something a freeze, wait
  600 frames and try circle and start.

## Report
### Route
Which steps and chapters you saw, and what you could not reach.
### Issues
Most severe first, one line each: `- [ ] step NNNN - severity - screen - what is wrong - "quoted text as shown"`,
citing the session directory and the step whose shot shows it. Severity: blocker, text, wording.
### Notes
What the next playtester should know.
