# Reverse-engineering notes

One file per subsystem (text engine, pointers, compression, font, graphics). Mark every finding with how far it is
proven, so a later session doesn't build on a guess:

- **verified** - and how: a decoded known string, a corrupt-and-boot test, a breakpoint hit on the drawing path, a
  passing roundtrip test. Name the test or savestate.
- **guess** - and why it seems likely (byte pattern, another game, an earlier patch's notes). Promote it to verified
  before code depends on it.

Addresses are for the dump in `rom.sha1` unless a note says otherwise.

| File | Covers | State |
|---|---|---|
| [text.md](text.md) | encoding, control codes, wrap, windows, font | main path verified in the emulator, rest from the disassembly |
| [engine.md](engine.md) | the English engine: proportional letters, window sizes, small buffers, heap and stack | verified on the marker build |
| [scripts.md](scripts.md) | event scripts (`.MSB`): opcodes, strings, size limits | rebuild verified; heap room is a guess |
| [exe.md](exe.md) | text ranges, pointers, free space, debug menus | from the disassembly |
| [saves.md](saves.md) | the game's flow table (every step), memory card layout | warp and edited step verified, rest from the disassembly |
| [graphics.md](graphics.md) | picture formats, list of Japanese drawn as graphics | formats verified |
| [subtitles.md](subtitles.md) | subtitles for the movie, the previews and voiced lines without text; voice numbers | verified in the emulator |
