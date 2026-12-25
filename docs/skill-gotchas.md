# Skill gotchas

One line each: the skill's reference file it belongs in, then the fact.

- `setup.md`: `emu.py --selfcheck` presses Start at frame 900, still inside the publisher logo on this PS1 game, and reports that input fails; `--frames 2400` passes.
- `platform-ps1.md`: zeros at the very start of the program can be a live buffer: here 80010000-80012000 is the memory-card block. Search the disassembly for references before calling a run of zeros free.
- `AGENTS.md.template`: `doctor.py` accepts `export SKILL=...` only on a line of its own, not inside a sentence or backticks.
- `emulator-qa.md`: on Windows, a harness can start a check with an invalid stdin handle; `emu.py` (and any `subprocess` call that captures output without setting `stdin`) then dies with `WinError 6`. Repo wrappers pass `stdin=subprocess.DEVNULL`, which the scripts they start inherit; a check that calls a skill script directly needs such a wrapper.
- `emulator-qa.md`: PCSX-Redux (QA fork): setting `PCSX.getRegisters().pc` from a breakpoint does not move execution; a string viewer should instead hand the draw call one long string with wait codes between the items.
- `emulator-qa.md`: `--mash` starts as soon as the pad queue is empty, including a queue a `--script` filled with `L.press`: a warp script must keep the queue busy (idle steps) until it has made its writes, or the mash drives the menu first.
- `platform-ps1.md`: growing the program moves the heap start, and a game can run its heap nearly full in the original (732 bytes left here): keep the heap's size by taking the bytes from the stack reserve, after painting the stack to see how deep it goes.
- `pipeline.md` §Marker: a marker line longer than a `sprintf` buffer overwrites its neighbour without a visible sign. List the buffers behind every `%d` string and check their size in the build.
- `emulator-qa.md` §Debug tool: hooking the script's "open window" call and changing its window number shows any string in any of the game's boxes, such as memory card errors that are hard to cause.
- `pipeline.md` §Width gate: `boxes.py` skips widths of `px` groups, so the project's own pixel check must also test the Japanese against each measured width; that caught two boxes measured too narrow.
- armips labels, macros and `equ` names ignore case: a macro `curwin` and a constant `CURWIN` clash with "Parse error".
