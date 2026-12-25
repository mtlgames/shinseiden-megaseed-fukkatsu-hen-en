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
- armips `equ` pastes text: `-SIZE` with `SIZE equ A + B` gives `-A + B`. Put brackets around every sum.
- `platform-ps1.md` §FMV: run-time subtitles need no re-encoded movie: mix the text into each decoded strip in the MDEC callback, just before its LoadImage; elsewhere read the back buffer's rows after DrawSync, mix, write back (`asm/subs.asm`). Time them by the game's own voice-start clock.
- `emulator-qa.md`: PCSX-Redux `L.shot(name)` writes the name as given: without `.png` the file has no extension, and `sheet.py` only takes `f<number>.png`.
- armips labels, macros and `equ` names ignore case: a macro `curwin` and a constant `CURWIN` clash with "Parse error".
- `platform-ps1.md` §FMV: PS1 `.IXA`/`.STR` files unpacked by mkpsxiso hold 2336-byte sectors. ffmpeg reads them after each sector gets its 16-byte header back and the whole a `RIFF`/`CDXA` head (`-f psxstr`, one channel at a time): `tools/voices.py`. Narration with no on-screen text hides in the XA channels, so transcribe every channel in phase 1.
- `platform-ps1.md` §FMV: faster-whisper on Windows needs `site-packages/nvidia/{cublas,cudnn}/bin` on PATH, else `cublas64_12.dll is not found`; and `cmd | tail` hides that failure behind exit code 0.
- `pipeline.md` §Width gate: "longest name + longest type" can fail on a pair that never occurs; read the pairs from the game's unit table (`tools/width_gate.py`).
- `translation.md` §Review: `batches.py check` counts a page's rows; a page the original scrolls by itself (dots, a robot's scan) must be let through, and rows of dots must not get an added pause.
- `translation.md` §Voiced FMV: the review agent `antigravity:gemini-4-neon-high` hears `.wav` files it is pointed to; asked without the transcript for one row per phrase, it found words Whisper large-v3 had dropped and its times match the silences in the sound (`tools/listen.py`).
- `translation.md` §Voiced FMV: Whisper writes "ご視聴ありがとうございました" over the silence after a clip; compare two models before believing a last line.
- `translation.md` §Review: a string that clears the window before its text shares its page with the next string, not the one before; grouped wrongly, glued words between the two went unseen (`tools/flow.py`).
- `qa_gate.py`: `MANIFEST.ok` keeps the hashes of every chapter that ever had an ok, so a verdict written by hand passes that text for good; `init --new-round` clears it.
- `emulator-qa.md` §Debug tool: on PS1, writing a string-viewer chunk over ~4 KB at `0x8000D100` runs past `0x8000E000` into live BIOS/kernel memory and hangs silently inside `DrawString`; cap `CHUNK_BYTES <= 0x0C00` (3 KB) in `cover_all.lua`.
- `graphics.md` §Edit and re-import: a picture repacked by a fresh LZSS pass goes into the patch whole (original art, packed anew) and `patchaudit.py` passes it; repack against the original block, keeping its items (`tools/lzss.py` `like=`).
- `graphics.md` §Survey: writing painted on battle maps (road markings) shows only when the maps are rendered from their layout; tile sheets alone miss it.
- `graphics.md` §Edit and re-import: PS1 isometric tiles packed tightly in a page are read a pixel or two past their edge; bright paint redrawn to the edge showed as a dotted line on another cell, seen only in game.
- `assets/release.py`: its `subprocess.run` calls need `stdin=subprocess.DEVNULL` when a harness starts it with an invalid stdin handle.
