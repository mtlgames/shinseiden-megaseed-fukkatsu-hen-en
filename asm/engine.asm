; English text engine for SLPS_009.25 (notes: docs/re/engine.md). Assembled by tools/build.py onto a copy of the program
; that has already been made longer (EXT_START..EXT_END, zero filled).
;
; What it adds:
;   control code 0B   the rest of the string is proportional (one pixel width per letter, table Widths)
;   control code 0C   back to the fixed 6 px letters (numbers in columns)
; A string starts fixed, so the game's own number formats stay in their columns.
; A window keeps its cursor as a column of 6 px (+8) and, new, 0-5 px more (+27). The same pair for the hanging
; indent is +22 / +23.

.psx
.open EXE_OUT, 0x8000F800

CURWIN      equ 0x0EC0      ; gp offset: index of the current window
CREDIT      equ 0x0CB0      ; gp offset: frames the last letter waited too long
WINDOWS     equ 0x800CD588
LINEBUF     equ 0x800B4038  ; 4 bpp, 12 rows, as wide as the window
GLYPH       equ 0x800C7718  ; the fetched letter, one byte per pixel, 16 per row

W_COL       equ 0x08
W_ROW       equ 0x09
W_PXW       equ 0x0E
W_VX        equ 0x12
W_VY        equ 0x14
W_SPEED     equ 0x20
W_INDENT    equ 0x22
W_FRESH     equ 0x24        ; "just cleared" flag; its word is cleared whole by the game, which also clears W_SUB
W_SUB       equ 0x27

WaitFrames  equ 0x80059A98
FetchGlyph  equ 0x80059658
LoadImage   equ 0x8006BB14
memset      equ 0x80081D50

; reg = the current window
.macro getwin,reg,tmp
    lw      tmp,CURWIN(gp)
    lui     reg,hi(WINDOWS)
    sll     at,tmp,2
    addu    tmp,tmp,at
    sll     tmp,tmp,3
    addiu   reg,reg,lo(WINDOWS)
    addu    reg,reg,tmp
.endmacro

; ---------------------------------------------------------------- hooks in the game's code

.org 0x8001E6D4 + 4 * 0x0A          ; control code jump table: 0B, 0C
    .word   CodeProportional
    .word   CodeFixed

.org 0x800577BC                     ; control code 09 (the delay slot keeps the original addiu s1)
    j       IndentHere

.org 0x800577F8                     ; does the next letter need a new line?
    j       NeedsNewline
    move    a2,a0

.org 0x8005761C                     ; end of the new-line routine: memset(line buffer)
    jal     NewlineTail

.org 0x80058514                     ; "next row": memset(line buffer)
    jal     NextRowTail

.org 0x8005839C                     ; "just cleared" is one byte now
    lbu     v0,W_FRESH(s1)

.org 0x80058490                     ; every string ends fixed
    j       StringEnd
    lw      ra,0x1C(sp)

.org 0x8005810C                     ; draw one letter
    j       DrawChar
    nop

.org 0x8005852C                     ; move the cursor (column, row)
    j       Locate
    addiu   sp,sp,-0x20

; menus are as wide as their longest row: strlen -> columns drawn
.org 0x8005B1B8
    jal     TextCols
.org 0x8005B1E0
    jal     TextCols
.org 0x8005B214
    jal     TextCols

.org 0x800447D4                     ; "From Start " row: pad to 18 chars so timestamps align with "Chapter %2d  Part %d"
    j       PadFromStart
.org 0x8005B4E0                     ; end of each menu row: extend selected row's red highlight
    jal     MenuRowDone
; boxes that size themselves to a message
.org 0x80033140                     ; victory and defeat conditions, centred
    jal     TextBox
    move    a0,a1
    addiu   t2,sp,0x10
    move    a2,v0
    j       0x800331A0
    move    a3,v1
.org 0x800332F4                     ; over a unit
    jal     TextBox
    move    a0,a1
    addiu   t3,sp,0x10
    move    a2,v0
    j       0x80033354
    move    a3,v1
.org 0x800334C4                     ; whose turn it is
    lui     t0,0x8008
    jal     TextBox
    addiu   t0,t0,0x669A
    move    a1,v0
    j       0x80033530
    move    a2,v1

; the heap starts after the new code and text
.org 0x8001E658
    .word   EXT_END
.org 0x8001E664
    .word   EXT_END
.org 0x8001FA94
    lui     a0,hi(EXT_END)
    addiu   a0,a0,lo(EXT_END)
; and keeps its size: the game left 64 KB for the stack and uses 9 (tools/debug/heap.py), so the stack gives the bytes
.org 0x8001FBEC
    addiu   a1,a1,-(0x10000 - (EXT_END - EXT_START)) / 4

; ---------------------------------------------------------------- new code

.org EXT_START
Proportional:   .word 0
Beat:           .word 0

.align 4
CodeProportional:
    li      v0,1
    lui     at,hi(Proportional)
    sw      v0,lo(Proportional)(at)
    j       0x800577C8
    addiu   s1,s1,1

CodeFixed:
    lui     at,hi(Proportional)
    sw      zero,lo(Proportional)(at)
    j       0x800577C8
    addiu   s1,s1,1

IndentHere:                         ; a0 = window
    lbu     v0,W_COL(a0)
    lbu     v1,W_SUB(a0)
    nop
    sll     v1,v1,8
    or      v0,v0,v1
    j       0x800577C8
    sh      v0,W_INDENT(a0)

NewlineTail:                        ; a0-a2 = memset's
    getwin  v0,v1
    lbu     v1,W_INDENT+1(v0)
    nop
    j       memset
    sb      v1,W_SUB(v0)

NextRowTail:                        ; v0 = window, a0-a2 = memset's
    j       memset
    sb      zero,W_SUB(v0)

Locate:
    getwin  v0,v1
    sb      zero,W_SUB(v0)
    lw      v1,CURWIN(gp)
    j       0x80058534
    nop

StringEnd:                          ; the end of the game's draw-string routine
    lui     at,hi(Proportional)
    sw      zero,lo(Proportional)(at)
    lw      s2,0x18(sp)
    lw      s1,0x14(sp)
    lw      s0,0x10(sp)
    jr      ra
    addiu   sp,sp,0x20

; v0 = pixels the character a0 moves the cursor, v1 = its first pixel column. Changes at only.
CharWidth:
    lui     v0,hi(Proportional)
    lw      v0,lo(Proportional)(v0)
    sltiu   at,a0,0x100
    beqz    at,@@wide
    move    v1,zero
    beqz    v0,@@fixed
    sltiu   at,a0,0x80
    beqz    at,@@fixed
    lui     v0,hi(Widths-0x20)
    addu    v0,v0,a0
    lbu     v0,lo(Widths-0x20)(v0)
    nop
    srl     v1,v0,4
    jr      ra
    andi    v0,v0,0xF
@@wide:
    jr      ra
    li      v0,12
@@fixed:
    jr      ra
    li      v0,6

; Called before each letter (a0 = a2 = string). Fixed strings go on in the original routine.
NeedsNewline:
    lui     v0,hi(Proportional)
    lw      v0,lo(Proportional)(v0)
    nop
    bnez    v0,@@own
    nop
    j       0x80057800
    li      t0,1
@@own:
    addiu   sp,sp,-0x18
    sw      ra,0x10(sp)
    lbu     a0,(a2)
    nop
    addiu   v0,a0,0x7F              ; 81-9F, E0-FC: two bytes
    andi    v0,v0,0xFF
    sltiu   v0,v0,0x1F
    bnez    v0,@@two
    addiu   v0,a0,0x20
    andi    v0,v0,0xFF
    sltiu   v0,v0,0x1D
    beqz    v0,@@one
    nop
@@two:
    li      a0,0x8140
@@one:
    jal     CharWidth
    nop
    move    t0,v0
    getwin  a1,v1
    lbu     v0,W_COL(a1)
    lbu     v1,W_SUB(a1)
    sll     at,v0,1
    addu    v0,v0,at
    sll     v0,v0,1
    addu    v0,v0,v1
    addu    v0,v0,t0
    lh      v1,W_PXW(a1)
    lw      ra,0x10(sp)
    addiu   sp,sp,0x18
    jr      ra
    slt     v0,v1,v0                ; past the right edge

; Draw the character a0. v0 = 1 if it waited (the caller then need not flush).
DrawChar:
    addiu   sp,sp,-0x38
    sw      ra,0x30(sp)
    sw      s0,0x18(sp)
    sw      s1,0x1C(sp)
    sw      s2,0x20(sp)
    sw      s3,0x24(sp)
    sw      s4,0x28(sp)
    sw      s5,0x2C(sp)
    andi    s2,a0,0xFFFF
    getwin  s1,v1
    move    s3,zero

; the typing speed. English takes about two letters for one Japanese character: proportional ones wait every other time
    lh      s0,W_SPEED(s1)
    nop
    blez    s0,@@instant
    nop
    lui     a0,hi(Proportional)
    lw      v0,lo(Proportional)(a0)
    lw      v1,lo(Beat)(a0)
    beqz    v0,@@wait
    xori    v1,v1,1
    sw      v1,lo(Beat)(a0)
    bnez    v1,@@draw
    nop
@@wait:
    lui     v0,0x800A
    lw      v0,-0x1A0(v0)           ; the speed option
    nop
    addiu   v0,v0,1
    mult    s0,v0
    lw      v0,CREDIT(gp)
    mflo    s0
    subu    s0,s0,v0
    blez    s0,@@credit
    negu    v0,s0
    jal     WaitFrames
    move    a0,s0
    subu    v0,v0,s0
    sw      v0,CREDIT(gp)
    b       @@draw
    li      s3,1
@@credit:
    b       @@draw
    sw      v0,CREDIT(gp)
@@instant:
    sw      zero,CREDIT(gp)

@@draw:
    move    a0,s1
    jal     FetchGlyph
    move    a1,s2
    jal     CharWidth
    move    a0,s2
    move    s4,v0                   ; width
    lbu     t0,W_COL(s1)
    lbu     t1,W_SUB(s1)
    sll     at,t0,1
    addu    t0,t0,at
    sll     t0,t0,1
    addu    s5,t0,t1                ; x
    lui     t2,hi(GLYPH)
    addiu   t2,t2,lo(GLYPH)
    addu    t2,t2,v1                ; first pixel of the letter
    lui     t3,hi(LINEBUF)
    addiu   t3,t3,lo(LINEBUF)
    lh      t4,W_PXW(s1)
    li      t5,12
    sra     t4,t4,1                 ; bytes per row
@@row:
    move    t6,s5
    addu    t7,s5,s4
    move    t8,t2
@@pixel:
    srl     v0,t6,1
    addu    v0,t3,v0
    lbu     a0,(t8)
    andi    v1,t6,1
    beqz    v1,@@even
    addiu   t8,t8,1
    lbu     v1,(v0)
    sll     a0,a0,4
    or      a0,a0,v1
@@even:
    sb      a0,(v0)
    addiu   t6,t6,1
    bne     t6,t7,@@pixel
    nop
    addiu   t2,t2,16
    addiu   t5,t5,-1
    bnez    t5,@@row
    addu    t3,t3,t4

    lhu     v0,W_VX(s1)
    lbu     v1,W_ROW(s1)
    sh      v0,0x10(sp)
    lhu     v0,W_VY(s1)
    sll     v1,v1,4
    addu    v0,v0,v1
    addiu   v0,v0,1
    sh      v0,0x12(sp)
    sra     v0,t4,1
    sh      v0,0x14(sp)
    li      v0,12
    sh      v0,0x16(sp)
    lui     a1,hi(LINEBUF)
    addiu   a1,a1,lo(LINEBUF)
    jal     LoadImage
    addiu   a0,sp,0x10

    addu    v0,s5,s4                ; the new cursor: column = x / 6, W_SUB = x % 6
    li      v1,6
    divu    v0,v1
    nop
    mflo    v0
    mfhi    v1
    sb      v0,W_COL(s1)
    sll     v1,v1,24
    sw      v1,W_FRESH(s1)          ; not fresh any more

    move    v0,s3
    lw      ra,0x30(sp)
    lw      s0,0x18(sp)
    lw      s1,0x1C(sp)
    lw      s2,0x20(sp)
    lw      s3,0x24(sp)
    lw      s4,0x28(sp)
    lw      s5,0x2C(sp)
    jr      ra
    addiu   sp,sp,0x38

; Size of the message a0: v0 = columns of 6 px its longest line needs, v1 = lines.
; Changes v0 v1 a0 a1 at t8 t9 only: the game's callers keep values in the other temporaries.
TextBox:
    addiu   sp,sp,-0x20
    sw      ra,0x10(sp)
    sw      a2,0x14(sp)
    sw      a3,0x18(sp)
    sw      t0,0x1C(sp)
    move    a1,a0
    move    t8,zero                 ; this line, px
    move    t9,zero                 ; longest line, px
    li      a3,1                    ; lines
    move    t0,zero                 ; proportional
@@next:
    lbu     a0,(a1)
    addiu   a1,a1,1
    beqz    a0,@@done
    sltiu   v0,a0,0x20
    beqz    v0,@@letter
    li      v0,0x0A
    beq     a0,v0,@@line
    li      v0,0x0D
    beq     a0,v0,@@line
    li      v0,0x0B
    beq     a0,v0,@@prop
    li      v0,0x0C
    beq     a0,v0,@@fixedcode
    li      v0,1
    beq     a0,v0,@@skip1
    li      v0,6
    beq     a0,v0,@@skip1
    li      v0,2
    bne     a0,v0,@@next
    nop
    b       @@next
    addiu   a1,a1,2
@@skip1:
    b       @@next
    addiu   a1,a1,1
@@prop:
    b       @@next
    li      t0,1
@@fixedcode:
    b       @@next
    move    t0,zero
@@line:
    slt     v0,t9,t8
    beqz    v0,@@shorter
    addiu   a3,a3,1
    move    t9,t8
@@shorter:
    b       @@next
    move    t8,zero
@@letter:
    sltiu   v0,a0,0x81
    bnez    v0,@@single
    addiu   v0,a0,-0xA1             ; A1-DF: one-byte kana
    sltiu   v0,v0,0x3F
    bnez    v0,@@six
    nop
    addiu   a1,a1,1
    b       @@next
    addiu   t8,t8,12
@@single:
    beqz    t0,@@six
    lui     v0,hi(Widths-0x20)
    addu    v0,v0,a0
    lbu     v0,lo(Widths-0x20)(v0)
    nop
    andi    v0,v0,0xF
    b       @@next
    addu    t8,t8,v0
@@six:
    b       @@next
    addiu   t8,t8,6
@@done:
    slt     v0,t9,t8
    beqz    v0,@@columns
    nop
    move    t9,t8
@@columns:
    addiu   v0,t9,5
    lui     v1,0x2AAA               ; / 6
    ori     v1,v1,0xAAAB
    multu   v0,v1
    move    v1,a3
    mfhi    v0
    lw      ra,0x10(sp)
    lw      a2,0x14(sp)
    lw      a3,0x18(sp)
    lw      t0,0x1C(sp)
    jr      ra
    addiu   sp,sp,0x20

TextCols:                           ; strlen for menu rows
    addiu   sp,sp,-0x18
    sw      ra,0x10(sp)
    jal     TextBox
    nop
    lw      ra,0x10(sp)
    nop
    jr      ra
    addiu   sp,sp,0x18

; After drawing a menu row (0x8005B4D8), if its color is 0x4F (selected: white on red),
; fill the rest of the row in LINEBUF with color 4 so proportional text doesn't leave a gap.
MenuRowDone:
    addiu   sp,sp,-0x20
    sw      ra,0x18(sp)
    getwin  t0,t1
    lbu     v0,0x1C(t0)
    nop
    li      v1,0x4F
    bne     v0,v1,@@skip
    nop
    lbu     t1,W_COL(t0)
    lbu     t2,W_SUB(t0)
    lh      t4,W_PXW(t0)
    sll     at,t1,1
    addu    t1,t1,at
    sll     t1,t1,1
    addu    t1,t1,t2                ; start x in pixels
    slt     v0,t1,t4
    beqz    v0,@@skip
    nop
    lui     t3,hi(LINEBUF)
    addiu   t3,t3,lo(LINEBUF)
    sra     t5,t4,1                 ; bytes per row
    li      t6,11                   ; rows (0..10, matching the glyph height)
@@mrow:
    move    t7,t1
@@mpix:
    srl     v0,t7,1
    addu    v0,t3,v0
    lbu     a0,(v0)
    andi    v1,t7,1
    beqz    v1,@@meven
    nop
    andi    a0,a0,0x0F
    ori     a0,a0,0x40
    b       @@mstore
    nop
@@meven:
    andi    a0,a0,0xF0
    ori     a0,a0,0x04
@@mstore:
    sb      a0,(v0)
    addiu   t7,t7,1
    bne     t7,t4,@@mpix
    nop
    addiu   t6,t6,-1
    bnez    t6,@@mrow
    addu    t3,t3,t5

    lhu     v0,W_VX(t0)
    lbu     v1,W_ROW(t0)
    sh      v0,0x10(sp)
    lhu     v0,W_VY(t0)
    sll     v1,v1,4
    addu    v0,v0,v1
    addiu   v0,v0,1
    sh      v0,0x12(sp)
    sra     v0,t5,1                 ; halfwords wide
    sh      v0,0x14(sp)
    li      v0,11
    sh      v0,0x16(sp)
    lui     a1,hi(LINEBUF)
    addiu   a1,a1,lo(LINEBUF)
    jal     LoadImage
    addiu   a0,sp,0x10
@@skip:
    lw      ra,0x18(sp)
    addiu   sp,sp,0x20
    j       0x800584D4
    nop

PadFromStart:
    addiu   v1,s1,11
    addiu   at,s1,18
    li      v0,0x20
@@pfs:
    sb      v0,(v1)
    addiu   v1,v1,1
    bne     v1,at,@@pfs
    nop
    sb      zero,(v1)
    j       0x800447D8
    nop

; one byte per ASCII code from 20: first pixel column << 4 | width (tools/font.py)
Widths:
    .incbin WIDTHS_BIN

.align 4
EngineEnd:
.if EngineEnd > POOL_START
    .error "the engine runs into the text pool"
.endif

.include "asm/subs.asm"

.close
