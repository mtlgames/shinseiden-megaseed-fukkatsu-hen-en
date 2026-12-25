# Subtitles for speech with no text on screen

Text and times: `script/voice.tsv`. `tools/subs.py` lays it out and packs it, `asm/subs.asm` draws it. Tests: `tests/test_subs.py`, `tests/test_engine.py`. **Verified (emu)** on the opening movie, the
20 previews (the log shows every subtitle come up) and 3 event scripts (MEGA06_2, MEGA08B1, MEGAEND3) unless a line says otherwise.

## The table

`script/voice.tsv`: id, file, channel, start, end (seconds of the clip), speaker, box (`subtitle`), Japanese, English.
`tools/batches.py` treats it as script: lint (glossary, 80 letters, two rows), `fix`, batch b026 for the review, and the
chapter "spoken lines" of the story pass. One line is one subtitle: a longer sentence is cut at a pause of the speaker.

- **Japanese:** from three listeners that worked apart: Whisper large-v3 and large-v3-turbo (`tools/transcribe.py --words`)
  and the review agent, which hears sound files (`tools/listen.py`). Where they differ, the name or word the story gives
  was taken. No person who knows Japanese has listened.
- **Times:** the first and last word from Whisper, moved to the agent's phrase start where they were 0.4 s or more apart;
  the slow clips with echo (T24 to T28) by the silences in the sound.
- **Speaker:** the first of the three numbers of a voice line is the speaker (1 Yuki, 14 Min, 15 Ligna, 17 Meysarth,
  25 Hantern, 26 Casanule, 0 staff and announcements; the script lines that play them carry the names), and the voices
  the agent describes fit.
- Not in it: channels 13-15 of MEGA_Y00 and 7-15 of MEGA_Y01 repeat "When a Star Falls"; MOPA.STR and MOPB.STR hold no
  speech.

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
- Their words are already on screen as dialogue, so they are not in the table: T25 channel 14 (Breth-O's last words,
  MEGA12A4 and MEGA12B1), T26 channel 1 (Meysarth, MEGA13A4).
- No script plays them (T24 6, T25 3, 17 and 18, T27 1, T28 1). They have subtitles in case the program does.

## Limits

- Two rows of 250 pixels and 80 letters in all; `subs.py` refuses a longer line. At most 20 letters a second (the test).
- Screen row: movies 200, previews 178 (above the "Next Preview" bar), events and battles 24 (the dialogue window is at the
  bottom).
- The text pool holds all of it with about 1000 bytes to spare. To make room: raise `SUB_START` and `EXT_END` in
  `tools/insert.py` together, and `VARS` in `tools/debug/subs.lua` (the stack gives the bytes, see [engine.md](engine.md) §Memory).

Shots of every subtitle in a scene: `tools/debug/try_warp.py 13 --rom build/megaseed_en.cue --lua tools/debug/subs.lua`.
