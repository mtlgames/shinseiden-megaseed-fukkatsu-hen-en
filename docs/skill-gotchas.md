# Skill gotchas

One line each: the skill's reference file it belongs in, then the fact.

- `setup.md`: `emu.py --selfcheck` presses Start at frame 900, still inside the publisher logo on this PS1 game, and reports that input fails; `--frames 2400` passes.
- `AGENTS.md.template`: `doctor.py` accepts `export SKILL=...` only on a line of its own, not inside a sentence or backticks.
