# English text engine, windows and memory

Code: `asm/engine.asm`, put into the program by `tools/insert.py`. Tests: `tests/test_engine.py`. Verified in the
emulator on the marker build (every scene of `tools/debug/scenes.tsv`, and with the interpreter through
`tools/debug/view.py`) unless a line says otherwise.

## What it does

- Control code `0B` (`{prop}`): the rest of the string has letters of their own width. `0C` (`{fixed}`): back to 6 px
  letters. A string starts fixed, so the game's own `HP %3d/%3d` keeps its columns. The build puts `{prop}` in front of
  every English string.
- Widths come from the font itself (`tools/font.py`): ink + 1 px, space 3, digits 5 ("4" is 6). The build, the lint and
  the engine use one table.
- The build breaks lines at words (`entext.Page`), through the strings that share a page. The engine still breaks at the
  box's edge, by pixels, as a last resort.
- The menus and popups that size themselves by text length now use pixels.
- Proportional letters wait only every other time, so English types about as fast as the Japanese did.
- `MenuRowDone` (hook at `8005B4E0`) fills the rest of a selected menu row (`color == 0x4F`) across `LINEBUF` (11 rows) with palette index `4` so proportional labels leave no dark-blue gap; `PadFromStart` (hook at `800447D4`) pads the fixed-width `From Start ` save row to 18 chars so its timestamp aligns with `Chapter %2d  Part %d`.

## Windows (table at 800865AC, 14 bytes each)

| Window | Text area | Use |
|---|---|---|
| 0 | 240x64, 4 rows | dialogue, game over line |
| 1 | 240x64 | win and lose conditions |
| 4 | 80x16 | terrain effect |
| 5, 6 | 128x48 | name, HP and BP |
| 7 | 64x96 | status |
| 9 | 64x144 | map info, behind a debug switch |
| 10 | 64x32 | HP during an attack |
| 11, 12, 13 | sized by the menu code (8005B0C0), 8 rows at most | menu, its submenu, a third |
| 14, 17 | sized by the text, 40 columns and 3 rows at most | popup, turn popup |
| 18 | 240x32 | memory card messages of the save screen |
| 19 | 240x64 | memory card messages of the card check |
| 20 | 240x80 | turn number, laid over window 1 |

The measured width of each text group: `docs/boxes.tsv`. Two limits don't show in a shot:

- Window 11's picture sits at VRAM x 960 and window 12's at 980: while a submenu is open, the first menu's text must stay
  within 64 px, or the submenu draws over it.
- The game formats some lines into small buffers: 24 bytes for the weapon line (800831E0, a pointer table follows), 16
  for a line of the status window, 40 for a save's row and for the save list's title. `tools/insert.py` stops the
  build when a line could be longer.

## Memory

- The program grows by 17 KB at its end (800CD950..800D1D50): engine code, then the strings that outgrew their place.
  The marker text uses 6.4 of the 14.3 KB for strings.
- The heap started there. It now starts 17 KB later and ends 17 KB later: the game kept 64 KB free for the stack (8001FBEC)
  and that is now 47 KB. Deepest stack over all 297 scenes: 8,880 bytes (`tools/debug/heap.py`). Not measured: attack animations and the
  ending's movies.
- Keep the heap's size as it was. Battles fill it: the original has 732 bytes left in battle 29 (step 185). With a heap
  16 KB smaller, battle 34 was down to 912 bytes.
- Heap blocks: 12 bytes each at 800C44B8 (start, size, state; state 2 = free).

## Inserting program strings

A string stays in place when it fits up to the next string; else it moves to the pool and every reference follows (pointer
slots, and `lui`/`addiu` pairs where nothing else uses the `lui`). Exceptions:

- 0x08CC4, 0x90410, 0x90418 are copied by the code in a fixed number of bytes (13, 7, 7): the English must fit.
- 0x7706C is the save's name in the console's memory card screen: full-width letters, 31 at most.
- 8005E660 looks like a reference to 80086A68 but is the end of the save header the code copies.

The event scripts are rebuilt whole, so their strings can have any length; a script's size must stay under 64 KB (the
longest marker script is 26,942 bytes).

## Left as it is

In the right half of a window each letter has a paler pixel on its right side. The original draws Japanese the same way
in this emulator (compared on window 18).
