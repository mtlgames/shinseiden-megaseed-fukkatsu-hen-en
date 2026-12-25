# Graphics formats and graphics-text survey

## Formats
**Verified**: `tools/lzss.py --check` decodes all 3,516 blocks and they survive re-encoding; `tools/gfx.py` exports 3,713
pictures that look right. Our packing is about 3% larger than the original's.

- **LZSS block:** "LZSS", u32 packed size, u32 unpacked size, u32 mode (low 3 bits 0 = stored). Decoder 80059ED4.
- **CHAR (`.CHR`):** "CHAR", u16 width/height at 8/0xA, u8 frame count at 0xC, u8 flags at 0xD (bit 0: 8bpp, else 4bpp),
  u32 palette offset at 0x18, frame offsets from 0x1C. Each frame: 8-byte header (u32 1 = LZSS follows), then pixels.
- **`.ANI`:** "MEGASEED ANIME20", named parts holding LZSS blocks with CHAR inside. **`.ENE`:** two LZSS blocks with CHAR.
- **`.MAP`:** u32 8, u32 offset of block 2; block 1 = layout, block 2 = 24 palettes of 256 colours, then 256-wide 8bpp pages.
  Block 1 is width, height, ..., then (ending 160 bytes before its end) width x height cells of 4 bytes, byte 0 the tile.
  Tiles are 48x23 diamonds, 5 and 4 to a 28-line band (`tile_origin`, `diamond` in `tools/gfx_en.py`); cell (r, c) stands
  at x = (r - c) * 24, y = (c + r) * 12 (c runs down-left on screen, r down-right; swapping them still looks like
  a map but cuts multi-tile writing apart).
- A cell reads past its own diamond into the neighbouring diamond of the page. Bright paint redrawn right up to a
  tile's edge showed in game as a dotted line on another cell (nowhere near in a render from the file), so the STOP
  letters keep `ROAD_RIM` from every tile edge.
- Re-pack an edited block with `lzss.encode(new, like=old_block)`: a fresh pass repacks the whole picture, so the
  release patch then carries all of it (about 100 KB a map), which `patchaudit.py` cannot see through.
  Rendering the cells this way shows the whole map: do it when surveying, the tile page alone hides multi-tile writing.
- **`.TIM`:** the standard console format.
- `FACE/SEI`, `YUI` and `ZEGU.CHR` are not exported by `gfx.py` (palette before the pixels); they are portraits, no text.

## Survey: Japanese drawn as graphics
Method: every exported picture and map tileset viewed on contact sheets, plus the attract movie and New Game's opening in
the emulator every 100 frames. WALK, ATTACK, EVENT, FACE and the battle ANIME files hold no text.

**State:** every row is redrawn by `tools/gfx_en.py` from `gfx/text.tsv` (tested in `tests/test_gfx_en.py`), except the
logo itself (`LOGO.TIM`, `LOGO0.TIM`, `LOGO_S.CHR`, the movies): kept Japanese, because it has no official English version
(`docs/decisions.md` D5). On the two title pictures the company name サンライズ is redrawn as "SUNRISE". Seen in the game from
a cold boot: a card, "Next Episode", the title, the staff roll. Not yet: the preview's title, name tags, "The End".

- `ANI` files: a table of part offsets at 0x258; parts start on 0x200 steps + 0x24, so a redrawn part must fit its slot.
- `ROLL.DAT`: a table of 175 offsets, then one CHAR per line; the game centres each line by its picture's width.

| Where | Japanese | Notes |
|---|---|---|
| `MAP/MAP10.MAP`, `MAP21.MAP` | 止まれ | painted on the road at the gate, across map tiles |
| `SYS/LOGO.TIM` | 神聖伝メガシード 復活編, サンライズ | title screen |
| `SYS/LOGO0.TIM` | same, 復活篇 | variant; use unknown |
| `SYS/LOGO_S.CHR` | same, small | |
| `SYS/TITLE/ST_01.CHR` | 遺伝子の継承者 | chapter card, "SCENE nn" is English already |
| `ST_02` | 孤独な戦士 | |
| `ST_03` | 秘密組織ジーン | |
| `ST_04` | 魔神ブレスオー | |
| `ST_05` | 第三支部崩壊 | |
| `ST_06` | 再会と別れ | |
| `ST_07` | 運命の選択 | |
| `ST_08` | 覚醒、究極形態 | |
| `ST_09` | 明かされた真実 | |
| `ST_10` | 造られしモノ | |
| `ST_11` | 月の守護者 | |
| `ST_12` | 限界時間 | |
| `ST_13` | 運命の四行詩 | |
| `ST_14` | 星が堕ちる時 | "FINAL SCENE" |
| `ST_18` | 覚醒、究極形態 | |
| `ST_19` | 失われた絆 | |
| `ST_20` | 生命の価値 | |
| `ST_21` | 破壊プログラム起動 | |
| `ST_22` | 敵基地、強襲 | |
| `ST_23` | メイザースの脅威 | |
| `ANIME/Y/YOKOKU02-14, 18-23.ANI` (19) | 次回予告 and the chapter title | the rest of the preview is English already |
| `SYS/LUPPART.CHR` | ユウキ セイ ゼグ ユイ | level-up name tags |
| `PICTURE/2/END.CHR` | 終 | |
| `SYS/ROLL.DAT` | staff roll, 175 offsets (120 text lines) | cast and staff names; offset table first |
| `STR/OPF.STR`, `MOPA.STR` or `MOPB.STR` | 神聖伝メガシード 復活編 logo | inside the video, seen in both the attract movie and New Game's opening; which file holds which is not checked |

Already English: `OVER.TIM`, `CONT.CHR`, BPMARK, SYSPART1/2, WIN_*.CHR.

### Still to check (add a row if any shows up)
- **Movies:** none has been looked at frame by frame. The only speech is in OPF, which has subtitles ([subtitles.md](subtitles.md)).
- Which chapter uses each of cards 18-23 (a branch, by the numbering: guess).
- `FACE/SKYVECTR.CHR`: hand-drawn スカイベクター placeholder; the program never names it (guess: unused).
- Map tilesets: many hold a hazard-striped marker with a 止-like sign, in a slot that looks unused (the map editor's
  "off limits" tile). All maps were rendered from their layouts in palette 0: the only writing is the road marking
  止まれ on MAP10 and MAP21, redrawn as STOP.
- The command-room wall screen (event maps) has a green plate with three smudges a few pixels high: unreadable at any
  zoom, left as art.

## Developer's own spellings (preview cards)
Kreuzfeld, Miksoma, Breth-O, Lakross, Arbo, Hantern, Casanule, Kikan, Min, Ligna, Meysarth. In `glossary.md`.
