# Text engine

"Verified (emu)" = seen in the emulator with `tools/debug/probe_text.lua` from `work/states/jp_dialogue1.sstate`
(first dialogue of New Game). "Disassembly" = read from the code only (`tools/re_dis.py ADDRESS`).

## Encoding
- Shift-JIS, two bytes per full-width character, strings end in `00`. **Verified (emu)**: the bytes given to the draw
  function are the script's own bytes.
- ASCII 0x20-0x7F is drawn as is, half width (6 px); full width is 12 px; lines are 16 px apart. **Verified (emu)**:
  English lines drawn in the dialogue box with no code change. The box holds 40 half-width columns and 4 rows, the name
  line included.
- Half-width kana 0xA1+ use one byte. Used once in `MEGA13A2@0x13AF` (`ﾏｼﾝ` = `CF BC DD`). Disassembly + phase 4 audit.

## Control codes
| Code | Meaning | State |
|---|---|---|
| `01 xx` | colour: `0E` yellow (names), `0F` white, `0A` (used once in `BTL01_1@0x54F`) | verified (emu) for 0E/0F |
| `02 lo hi` | wait that many frames | verified (emu) |
| `03` | wait for the button | disassembly |
| `04` | wait for the button, then clear the box | verified (emu) |
| `05` | clear the box | disassembly |
| `06 xx` | select window xx | disassembly |
| `09` | set the indent to the current column | verified (emu) |
| `0A` | new line, indent back to 0 | verified (emu) |
| `0D` | new line, indent kept | verified (emu) |
| `00` | end | verified (emu) |
| `07 08 0B 0C` | stop the handler; no string uses them | disassembly |

Usual dialogue shape: `01 0E NAME 01 0F 0A 20 text... 04 00`.

Wrapping is automatic at the window's width, **by character**: English words are split ("lin/e"), verified (emu). A
kinsoku table at 8001E694 keeps `。，．）」` and others off the line start (disassembly). So either every line break is
placed by the build, or a word wrap is added (phase 5).

## Code (addresses in RAM; file offset = address - 0x8000F800)
| Address | What |
|---|---|
| 80058320 | draw string, a0 = string. Verified (emu): breakpoint hit for each dialogue line |
| 80066DA0 | return address of that call in the event-script interpreter |
| 8005810C | draw one character |
| 80057644 | control codes; jump tables 8001E6D4 and 8001E70C |
| 800577F8 | wrap |
| 80059480, 80059160, 80059658 | fetch a glyph, code to index, colour it |
| 80057BDC | loads the font; pointer kept at 800A0244 |

Windows: 0x18 structs of 40 bytes at 800CD588, current index at 800A0098. +4 columns (6 px each), +5 rows, +8/+9 cursor
column/row, +A/+C x/y, +E/+10 width/height in px, +12/+14 VRAM x/y, +1C colour, +20 text speed, +22 indent column, +24
new-line flag. Disassembly.

## Font: `DATA/SYS/FONTS.BIN` (61,051 bytes, 1 bit per pixel)
| Offset | Glyphs | Size |
|---|---|---|
| (c - 0x21) * 11 | ASCII 0x21-0x7F | 11 bytes, 6x11 px |
| 0x415 + (c - 0xA1) * 11 | half-width kana | 11 bytes |
| 0x6CA + index * 17 | full-width non-kanji from 0x8140 | 17 bytes, 11 rows of 12 bits |
| 0x2996 + index * 17 | JIS level-1 kanji from 0x889F | 17 bytes |

Disassembly, and the ASCII set is seen on screen.
