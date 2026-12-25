# Subtitles for speech with no text on screen

Text and times: `script/voice.tsv` (the Japanese was taken down by ear). `tools/subs.py` lays it out and packs it,
`asm/subs.asm` draws it. Tests: `tests/test_subs.py`, `tests/test_engine.py`. **Verified (emu)** on the opening movie, 8 of the
20 previews and 3 event scripts (MEGA06_2, MEGA08B1, MEGAEND3) unless a line says otherwise.

## How it works

- One text at a time is drawn into a 256x26 bitmap with 2 bits a pixel (outline, letter), from the game's own font.
- **Movies** (player 8005CA60, 24-bit, 320x240): the bitmap is mixed into each decoded 16-pixel strip just before it is
  sent to video memory (8005C8AC). No movie data is changed.
- **Everything else**: the two routines that show a finished picture (8005F3A8 animations, 8005F454 events and battles)
  read the text's rows of the back buffer, mix the bitmap in and write them back. It uses 6.7 KB of stack while it does.
- **Which text:** a voice is started by number (8003E564), a movie by its row in the table at 80086800. The table made by
  `subs.py` has one track per number. Time runs on the game's clock (800A0250, 60 a second) from the moment the
  voice starts (800A0138), so a slow picture doesn't shift it. When the voice stops (800A024C), so does the text.
- Movies and previews last as long as on the original disc, to the frame or one off (movies and previews 2 and 13 timed).

## Voice numbers

File * channels + channel, with a base per file family: MEGA_T 0 (32 channels), MEGA_H 0x400 (16), MEGA_Y 0x480 (16), MEGA_S 0x500
(32), MEGA_X 0x580 (8). Preview NN plays voice 0x47E + NN. A dialogue line names its voice by speaker, group and line
(script opcode 5C); row n of the table at 8008355C holds those three for voice n. `tools/voice_uses.py` lists who plays the
lines of `voice.tsv`:

- Played with no text: the news report (MEGA08A1, MEGA08B1), the alarm (MEGA06_2, MEGA06_3), the self-destruct announcements
  (MEGAEND3), Meysarth's defeat in battle (voice 899, called at 800412B8; not reached by a scene yet).
- Their words are already on screen, so no subtitle: T25 channel 14, T26 channel 1.
- No script plays them (T24 6, T25 3, 17 and 18, T27 1, T28 1). They have subtitles in case the program does.

## Limits

- Two rows of 250 pixels, about 50 letters each. `subs.py` cuts a longer line in parts and shares out its time.
- Screen row: movies 200, previews 178 (above the "Next Preview" bar), events and battles 24 (the dialogue window is at the
  bottom).
- The text pool holds all of it with about 670 bytes to spare. To make room: raise `SUB_START` and `EXT_END` in
  `tools/insert.py` together (the stack gives the bytes, see [engine.md](engine.md) §Memory).

Shots of every subtitle in a scene: `tools/debug/try_warp.py 13 --rom build/megaseed_en.cue --lua tools/debug/subs.lua`.
