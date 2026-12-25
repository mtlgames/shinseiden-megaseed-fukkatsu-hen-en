; Subtitles for speech with no text on screen (notes: docs/re/subtitles.md). Included by asm/engine.asm.
; The texts and times come from tools/subs.py, at SUB_TABLE.
;
; One text at a time is drawn into Bitmap: 256 x 26 pixels, 2 bits each, the leftmost in the lowest bits. Bit 0 = outline
; (black), bit 1 = letter (white, wins). From there it is mixed into the picture:
;   movie     into each 16-pixel strip of the decoded frame, before it is sent to video memory
;   the rest  into the finished back buffer, just before it is shown

StoreImage  equ 0x8006BB78
DrawSync    equ 0x8006B850
VSync       equ 0x8006FC58
PlayVoice   equ 0x8005E160
PlayMovie   equ 0x8005CA60
MOVIES      equ 0x80086800          ; 28 bytes per movie
SCREEN      equ 0x800C5D40          ; two DRAWENVs, 0x70 bytes apart
SCREEN_NOW  equ 0x800C5E20

; gp offsets
FONT        equ 0x106C              ; the letters: 11 bytes each from 21
VOICE_ON    equ 0x1074
CLOCK       equ 0x1078              ; screen refreshes since the start
VOICE_START equ 0x0F60              ; the clock when the voice began

SUB_ROWS    equ 26
BAND_ROWS   equ 13
BAND_FRAME  equ (256 * 2 * BAND_ROWS + 0x20)    ; equ pastes the text: keep the brackets

; SubVars
S_ON        equ 0x00                ; a track is running
S_ID        equ 0x04                ; the voice asked for last
S_START     equ 0x08                ; its clock
S_CUE       equ 0x0C                ; the subtitle now or next
S_TOP       equ 0x10                ; screen row
S_VISIBLE   equ 0x14                ; Bitmap is to be shown
S_DRAWN     equ 0x18                ; the subtitle Bitmap holds
S_MOVIE     equ 0x1C                ; a movie runs

.macro subvars,reg
    lui     reg,hi(SubVars)
    addiu   reg,reg,lo(SubVars)
.endmacro

; ---------------------------------------------------------------- hooks

.org 0x8003E564                     ; play voice number a0
    j       VoiceId
    addiu   sp,sp,-0x38
.org 0x8003E6A0
    jal     VoiceStart

.org 0x8005F3B8                     ; the two "show the finished picture" routines: DrawSync(0)
    jal     SubFrame
.org 0x8005F46C
    jal     SubFrame

.org 0x8005D28C                     ; play a movie
    jal     MoviePlay
.org 0x8005CF60                     ; a movie's frame is complete: VSync(0)
    jal     MovieTick
.org 0x8005C8AC                     ; a strip of it is decoded: LoadImage
    jal     MovieStrip

; ---------------------------------------------------------------- code

.org SUB_START
SubVars:
    .fill   0x20,0

VoiceId:
    subvars v0
    sw      a0,S_ID(v0)
    sw      zero,S_ON(v0)
    j       0x8003E56C
    slti    v0,a0,0x500

VoiceStart:                         ; a0 = file, a1 = channel
    addiu   sp,sp,-0x18
    sw      ra,0x10(sp)
    jal     PlayVoice
    nop
    lb     v0,VOICE_ON(gp)
    subvars v1
    beqz    v0,@@out
    lw      v0,VOICE_START(gp)
    lw      a0,S_ID(v1)
    jal     FindTrack
    sw      v0,S_START(v1)
@@out:
    lw      ra,0x10(sp)
    nop
    jr      ra
    addiu   sp,sp,0x18

; Start the subtitles of voice or movie a0, if it has any.
FindTrack:
    lui     t0,hi(SUB_TABLE)
    addiu   t0,t0,lo(SUB_TABLE)
    subvars t3
    sw      zero,S_ON(t3)
    sw      zero,S_VISIBLE(t3)
    li      t2,0xFFFF
@@next:
    lhu     t1,(t0)
    nop
    beq     t1,t2,@@none
    nop
    bne     t1,a0,@@next
    addiu   t0,t0,8
    lw      v0,-4(t0)
    lhu     v1,-6(t0)
    sw      v0,S_CUE(t3)
    sw      v1,S_TOP(t3)
    li      v0,1
    sw      v0,S_ON(t3)
@@none:
    jr      ra
    nop

; a0 = time since the start. v0 = 1 if a subtitle is to be shown; it is then in Bitmap.
SubTick:
    subvars t3
    lw      t0,S_CUE(t3)
    li      t4,0xFFFF
@@look:
    lhu     t1,(t0)
    lhu     t2,2(t0)
    beq     t1,t4,@@over
    sltu    v0,a0,t1
    bnez    v0,@@hide
    sltu    v0,a0,t2
    bnez    v0,@@show
    addiu   t0,t0,4
@@skip:
    lbu     v0,(t0)
    nop
    bnez    v0,@@skip
    addiu   t0,t0,1
    addiu   t0,t0,1                 ; the next one is at an even address
    li      v0,-2
    and     t0,t0,v0
    b       @@look
    sw      t0,S_CUE(t3)
@@over:
    sw      zero,S_ON(t3)
@@hide:
    sw      zero,S_VISIBLE(t3)
    jr      ra
    move    v0,zero
@@show:
    lw      v0,S_DRAWN(t3)
    lw      v1,S_CUE(t3)
    nop
    beq     v0,v1,@@ready
    li      v0,1
    addiu   sp,sp,-0x18
    sw      ra,0x10(sp)
    sw      zero,S_VISIBLE(t3)
    sw      v1,S_DRAWN(t3)
    jal     SubRender
    move    a0,t0
    lw      ra,0x10(sp)
    addiu   sp,sp,0x18
    subvars t3
    li      v0,1
@@ready:
    jr      ra
    sw      v0,S_VISIBLE(t3)

; Draw the text a0 into Bitmap: row, x, letters; 0A starts another row, x, letters; 00 ends.
SubRender:
    addiu   sp,sp,-0x20
    sw      ra,0x18(sp)
    sw      s0,0x10(sp)
    move    s0,a0
    lui     a0,hi(Bitmap)
    addiu   a0,a0,lo(Bitmap)
    move    a1,zero
    jal     memset
    li      a2,SUB_ROWS * 64
    lw      t9,FONT(gp)
@@line:
    lbu     t0,(s0)                 ; y
    lbu     t1,1(s0)                ; x
    addiu   s0,s0,2
@@letter:
    lbu     a0,(s0)
    addiu   s0,s0,1
    beqz    a0,@@outline
    li      v0,0x0A
    beq     a0,v0,@@line
    lui     v0,hi(Widths-0x20)
    addu    v0,v0,a0
    lbu     t8,lo(Widths-0x20)(v0)
    li      v0,0x20
    srl     t7,t8,4                 ; its first pixel column
    beq     a0,v0,@@advance
    andi    t8,t8,0xF               ; its width
    addiu   v0,a0,-0x21             ; * 11
    sll     v1,v0,1
    addu    v1,v1,v0
    sll     v0,v0,3
    addu    v1,v1,v0
    addu    t6,t9,v1
    li      t5,11
    sll     t4,t0,6
    lui     v0,hi(Bitmap)
    addiu   v0,v0,lo(Bitmap)
    addu    t4,t4,v0
@@row:
    lbu     a1,(t6)
    addiu   t6,t6,1
    sllv    a1,a1,t7
    move    a2,t1
@@pixel:
    andi    v0,a1,0xFF
    beqz    v0,@@rowdone
    andi    v0,a1,0x80
    beqz    v0,@@clear
    srl     v1,a2,4
    sll     v1,v1,2
    addu    v1,v1,t4
    andi    v0,a2,15
    sll     v0,v0,1
    li      a3,2
    sllv    a3,a3,v0
    lw      v0,(v1)
    nop
    or      v0,v0,a3
    sw      v0,(v1)
@@clear:
    sll     a1,a1,1
    b       @@pixel
    addiu   a2,a2,1
@@rowdone:
    addiu   t5,t5,-1
    bnez    t5,@@row
    addiu   t4,t4,64
@@advance:
    b       @@letter
    addu    t1,t1,t8

; every pixel beside a white one gets its outline bit. No letter touches the bitmap's edges (tools/subs.py), so the
; words left and right of a row's ends are harmless.
@@outline:
    lui     t0,hi(Bitmap+64)
    addiu   t0,t0,lo(Bitmap+64)
    li      t1,(SUB_ROWS - 2) * 16
    li      t2,0xAAAAAAAA
    lui     a3,0x8000
@@word:
    lw      a0,(t0)
    lw      a1,-4(t0)
    lw      a2,4(t0)
    and     a0,a0,t2
    srl     a1,a1,30
    andi    a1,a1,2
    sll     a2,a2,30
    and     a2,a2,a3
    sll     v0,a0,2
    srl     v1,a0,2
    or      v0,v0,v1
    or      v0,v0,a0
    or      v0,v0,a1
    or      v0,v0,a2
    beqz    v0,@@wordnext
    srl     v0,v0,1
    lw      a0,-64(t0)
    lw      a1,(t0)
    lw      a2,64(t0)
    or      a0,a0,v0
    or      a1,a1,v0
    or      a2,a2,v0
    sw      a0,-64(t0)
    sw      a1,(t0)
    sw      a2,64(t0)
@@wordnext:
    addiu   t1,t1,-1
    bnez    t1,@@word
    addiu   t0,t0,4
    lw      ra,0x18(sp)
    lw      s0,0x10(sp)
    jr      ra
    addiu   sp,sp,0x20

; In place of the DrawSync(0) before the picture is shown.
SubFrame:
    addiu   sp,sp,-0x28
    sw      ra,0x24(sp)
    sw      s0,0x10(sp)
    sw      s1,0x14(sp)
    sw      s2,0x18(sp)
    sw      s3,0x1C(sp)
    jal     DrawSync
    move    a0,zero
    subvars t3
    lw      v0,S_ON(t3)
    lb      v1,VOICE_ON(gp)
    beqz    v0,@@out
    lw      v0,S_START(t3)
    bnez    v1,@@playing
    lw      a0,CLOCK(gp)
    b       @@out
    sw      zero,S_ON(t3)
@@playing:
    jal     SubTick
    subu    a0,a0,v0
    beqz    v0,@@out
    lui     v1,hi(SCREEN_NOW)
    lb      v0,lo(SCREEN_NOW)(v1)
    lui     v1,hi(SCREEN)
    sll     t0,v0,3
    subu    t0,t0,v0
    sll     t0,t0,4
    addu    v1,v1,t0
    addiu   v1,v1,lo(SCREEN)
    lh      s1,(v1)                 ; the back buffer: x, y, width
    lh      s2,2(v1)
    lh      v0,4(v1)
    subvars t3
    addiu   v0,v0,-256
    sra     v0,v0,1
    addu    s1,s1,v0
    lw      v0,S_TOP(t3)
    lui     s0,hi(Bitmap)
    addiu   s0,s0,lo(Bitmap)
    addu    s2,s2,v0
    li      s3,2
    addiu   sp,sp,-BAND_FRAME
@@band:                             ; one line of text at a time
    move    t0,s0
    li      t1,BAND_ROWS * 16
    move    v1,zero
@@any:
    lw      v0,(t0)
    addiu   t1,t1,-1
    or      v1,v1,v0
    bnez    t1,@@any
    addiu   t0,t0,4
    beqz    v1,@@bandnext
    sh      s1,0x10(sp)
    sh      s2,0x12(sp)
    li      v0,256
    sh      v0,0x14(sp)
    li      v0,BAND_ROWS
    sh      v0,0x16(sp)
    addiu   a0,sp,0x10
    jal     StoreImage
    addiu   a1,sp,0x18
    jal     DrawSync
    move    a0,zero
    move    t0,s0
    addiu   t1,sp,0x18
    li      t2,BAND_ROWS * 16
    li      t4,0x7FFF
@@word:
    lw      v0,(t0)
    addiu   t0,t0,4
    move    t3,t1
@@pixel:
    beqz    v0,@@wordnext
    andi    v1,v0,3
    beqz    v1,@@clear
    andi    v1,v0,2
    beqz    v1,@@store
    nop
    move    v1,t4
@@store:
    sh      v1,(t3)
@@clear:
    srl     v0,v0,2
    b       @@pixel
    addiu   t3,t3,2
@@wordnext:
    addiu   t2,t2,-1
    bnez    t2,@@word
    addiu   t1,t1,32
    addiu   a0,sp,0x10
    jal     LoadImage
    addiu   a1,sp,0x18
    jal     DrawSync
    move    a0,zero
@@bandnext:
    addiu   s0,s0,BAND_ROWS * 64
    addiu   s3,s3,-1
    bnez    s3,@@band
    addiu   s2,s2,BAND_ROWS
    addiu   sp,sp,BAND_FRAME
@@out:
    lw      ra,0x24(sp)
    lw      s0,0x10(sp)
    lw      s1,0x14(sp)
    lw      s2,0x18(sp)
    lw      s3,0x1C(sp)
    jr      ra
    addiu   sp,sp,0x28

MoviePlay:                          ; a0 = the movie's row in MOVIES
    addiu   sp,sp,-0x18
    sw      ra,0x14(sp)
    sw      a0,0x10(sp)
    lui     v0,hi(MOVIES)
    addiu   v0,v0,lo(MOVIES)
    subu    v0,a0,v0
    li      v1,28
    divu    v0,v1
    nop
    mflo    a0
    jal     FindTrack
    addiu   a0,a0,SUB_MOVIE
    subvars t3
    lw      v0,S_ON(t3)
    li      v1,-1
    sw      v1,S_START(t3)
    sw      v0,S_MOVIE(t3)
    lw      a0,0x10(sp)
    jal     PlayMovie
    nop
    subvars t3
    sw      zero,S_MOVIE(t3)
    sw      zero,S_ON(t3)
    lw      ra,0x14(sp)
    nop
    jr      ra
    addiu   sp,sp,0x18

MovieTick:                          ; no strip is being decoded now
    addiu   sp,sp,-0x18
    sw      ra,0x10(sp)
    subvars t3
    lw      v0,S_MOVIE(t3)
    lw      v1,S_ON(t3)
    lw      a0,CLOCK(gp)
    beqz    v0,@@wait
    lw      v0,S_START(t3)
    beqz    v1,@@wait
    li      v1,-1
    bne     v0,v1,@@started
    nop
    move    v0,a0
    sw      a0,S_START(t3)
@@started:
    jal     SubTick
    subu    a0,a0,v0
@@wait:
    jal     VSync
    move    a0,zero
    lw      ra,0x10(sp)
    nop
    jr      ra
    addiu   sp,sp,0x18

MovieStrip:                         ; a0 = its place in video memory, a1 = its 24-bit pixels, 16 a row
    subvars t3
    lw      v0,S_MOVIE(t3)
    lw      v1,S_VISIBLE(t3)
    beqz    v0,@@send
    lh      v0,(a0)
    beqz    v1,@@send
    li      v1,2731                 ; / 24: which strip
    mult    v0,v1
    mflo    v0
    srl     v0,v0,16
    addiu   v0,v0,-2                ; the text is 256 of the picture's 320 pixels
    sltiu   v1,v0,16
    beqz    v1,@@send
    sll     v0,v0,2
    lui     t0,hi(Bitmap)
    addiu   t0,t0,lo(Bitmap)
    addu    t0,t0,v0
    lw      v0,S_TOP(t3)            ; * 48
    li      t2,SUB_ROWS
    sll     v1,v0,1
    addu    v0,v0,v1
    sll     v0,v0,4
    addu    t1,a1,v0
@@row:
    lw      v0,(t0)
    addiu   t0,t0,64
    move    t3,t1
@@pixel:
    beqz    v0,@@rownext
    andi    v1,v0,3
    beqz    v1,@@clear
    andi    v1,v0,2
    sltu    v1,zero,v1
    negu    v1,v1
    sb      v1,(t3)
    sb      v1,1(t3)
    sb      v1,2(t3)
@@clear:
    srl     v0,v0,2
    b       @@pixel
    addiu   t3,t3,3
@@rownext:
    addiu   t2,t2,-1
    bnez    t2,@@row
    addiu   t1,t1,48
@@send:
    j       LoadImage
    nop

.align 4
SubCodeEnd:
Bitmap:
    .fill   SUB_ROWS * 64,0
SubEnd:
.if SubEnd > EXT_END
    .error "the subtitle code runs past the program's end"
.endif
