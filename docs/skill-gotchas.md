# Skill gotchas

One line each: the skill's reference file it belongs in, then the fact.

- `setup.md`: `emu.py --selfcheck` presses Start at frame 900, still inside the publisher logo on this PS1 game, and reports that input fails; `--frames 2400` passes.
- `platform-ps1.md`: zeros at the very start of the program can be a live buffer: here 80010000-80012000 is the memory-card block. Search the disassembly for references before calling a run of zeros free.
- `AGENTS.md.template`: `doctor.py` accepts `export SKILL=...` only on a line of its own, not inside a sentence or backticks.
