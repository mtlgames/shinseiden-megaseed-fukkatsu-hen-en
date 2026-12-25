# Event scripts: `DATA/MACRO/**/*.MSB`

122 files, 6,149 strings, about 81,700 full-width characters. Tool: `tools/msb.py` (`--check`; a script name lists it).
**Verified**: `msb.py --check` takes every script apart and rebuilds it byte for byte.

- 0x40-byte header ("MSB\0" and a copyright line), then code. Interpreter 80066B5C, 0x6F opcodes, jump table 8001E974.
  Expressions: 8006611C, table 8001E90C.
- **No pointer table.** Strings sit inside the code as `02 len16 string`, so a string's length can change freely as long
  as the jumps are recomputed; `msb.build()` does that.

| Opcode | Meaning |
|---|---|
| `01 len16` | declare variables |
| `02 len16` | draw a string |
| `03 len16` | expression |
| `1E` | assign |
| `1F 20 21 24` + rel16 | if-not, jump, call, on-skip; signed, from the end of the operand |
| `22` `23` `25` | return, end, clear skip |
| `26` | print a number |
| `27` `28` | open, close a window |
| others | opcode and n expression arguments |

Meanings are from the disassembly; `02` is verified (emu).

## Loading and size limits
- A script is loaded whole into a block of the game's heap; base at 800C66B0, program counter at 800C66B4, u16 size at
  800C66B8. **Verified (emu)**: base 80107BD0 for MEGA01_1, strings read from inside it.
- The heap hands out blocks by size, so there is no fixed script buffer (disassembly: 80054F30 set-up, table of 12-byte
  entries at 800C44B8). Limits for grown scripts: jumps of at most 32 KB, the u16 size (64 KB), and heap room.
  The largest script today is MEGAEND3 at 23,209 bytes.
- Heap room is enough: every step loads on the marker build, whose scripts are longer than the Japanese. **Verified
  (emu)**, numbers in [engine.md](engine.md) §Memory.

## Speaker labels
58 different labels. Most lines: ユウキ 905, ユイ 454, マリィ 442, セイ 431, ゼグ 421. 敗北条件 ("defeat condition") is written in
the same shape but is not a speaker.
