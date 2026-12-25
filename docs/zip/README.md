# Shinseiden Megaseed: Fukkatsu-hen, English translation v{VERSION}

Unofficial fan translation of **神聖伝メガシード 復活編** (PlayStation, Banpresto, 1997). This download holds a patch and
this file, no game data. You need your own dump of the Japanese game. Do not share patched discs.

## Base disc

A single-track `.bin` with its `.cue`:

{BASE}

MD5 `de4e3e3fb49fa35dc9f7e34bab15a8c7`. Any other dump will not patch correctly.

After patching you should get:

{PATCHED}

## Patching

Use xdelta3 (command line), Delta Patcher (Windows) or any other xdelta front end:

```
xdelta3 -d -B 390457872 -s "Shinseiden Megaseed - Fukkatsu-hen (Japan).bin" Megaseed_Fukkatsu-hen_EN_v{VERSION}.xdelta megaseed_en.bin
```

Then make `megaseed_en.cue` beside it, with these three lines:

```
FILE "megaseed_en.bin" BINARY
  TRACK 01 MODE2/2352
    INDEX 01 00:00:00
```

## Playing

- Boot the disc from power-on. A savestate made on the Japanese disc (or on an older patch) still holds the old text.
- Memory card saves from the Japanese game load on the patched disc.
- The game confirms with circle. The title menu is Continue, Load, New Game.
- Tested in PCSX-Redux with a PS1 BIOS (SCPH-5500). Not tested on a real console.

## What is translated

Dialogue, menus, items and attacks, system and memory card messages, chapter cards, next-episode previews, level-up
name tags, "The End" and the staff roll. The opening movie, the previews and the voiced lines that had no text have
English subtitles.

## Known issues

- The game's logo (title screen and movies) stays in Japanese: it has no official English form.
- The developers' hidden debug menus stay in Japanese.
- Voices stay Japanese.

Report problems with a savestate or memory card save:
https://github.com/mtlgames/shinseiden-megaseed-fukkatsu-hen-en/issues

## Credits

Translation and tools: mtlgames. Made with extensive AI assistance (Claude by Anthropic).
Shinseiden Megaseed: Fukkatsu-hen is (c) Banpresto. This project is not affiliated with the rights holders.
