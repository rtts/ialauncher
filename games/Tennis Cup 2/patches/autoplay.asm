; Start Tennis Cup 2 with AdLib sound, and optionally go to the demo
;
; Usage: autoplay [1]
;
; Normally, to start the demo, the player has to press a key on the
; setup screen, press another one on the title screen, and walk to the
; TV screen in the hall. With "1" as its argument, the loader skips
; all of that:
;
;     original                          patched
;
;     0180 mov  ax, cs:[646ah]          0180 mov  byte [984h], 2
;     0184 call 0e88ah                  0185 jmp  03a6h
;     5457 mov  ax, 881h                5457 jmp  5466h
;     5533 cmp  word [3668h], 37h       5533 jmp  5ab2h
;     d60e mov  ax, 0                   d60e jmp  0d6beh
;
; 0180h is where the setup screen gets drawn, and 03a6h is where it
; continues after pressing space. [984h] is the video card, 2 is VGA.
; 5457h shows the hall, 5533h is where the player can start walking,
; and 5ab2h is the demo's TV screen. 0d60eh is where the title screen
; has been shown and the credits start, and 0d6beh is where it goes
; after Enter.
;
; The random numbers start with cs:[6304h]. The loader adds the time
; of day to it, to get a different match every time.

        org     100h

UNPACK  equ     0cb8h                   ; the unpacker's segment
FINAL   equ     155h                    ; its jump to the game
DATA    equ     12c9h                   ; the game's data segment
SOUND   equ     5252h
SEED    equ     6304h

        cld
        mov     sp, stack_top
        mov     bx, (end - $$ + 100h + 15) / 16
        mov     ah, 4ah                 ; shrink to what we use
        int     21h
        mov     [block + 4], cs
        mov     [block + 8], cs
        mov     [block + 12], cs
        mov     ax, 4b01h               ; load the game
        mov     dx, exe
        mov     bx, block
        int     21h
        jc      fail
        mov     ah, 62h                 ; bx = the game's PSP
        int     21h
        mov     es, bx
        mov     word [es:0ah], finished ; where it goes when it exits
        mov     [es:0ch], cs
        push    bx
        add     bx, 10h + UNPACK
        mov     es, bx
        cmp     word [es:FINAL], 0ff2eh ; only patch the version we know
        jne     .run
        cmp     byte [es:FINAL + 2], 2fh
        jne     .run
        mov     word [es:FINAL], 60cdh  ; int 60h
        mov     ax, 2560h
        mov     dx, unpacked
        int     21h
.run:   pop     bx
        mov     ds, bx
        mov     es, bx
        cli
        mov     ss, [cs:block + 16]
        mov     sp, [cs:block + 14]
        sti
        jmp     far [cs:block + 18]

fail:   mov     ax, 4c01h
        int     21h

; The game has been unpacked, and ds and es are its PSP
unpacked:
        add     sp, 6                   ; we won't return
        sti
        cld
        push    ds
        mov     bx, ds
        add     bx, 10h                 ; bx = the game's code segment
        mov     ax, cs
        mov     ds, ax
        lea     ax, [bx + DATA]
        mov     es, ax
        mov     word [es:SOUND], 1
        mov     es, bx
        cmp     byte [80h], 2           ; is our argument "1"?
        jb      .start
        cmp     byte [82h], '1'
        jne     .start
        mov     si, patches
.next:  lodsw
        test    ax, ax
        jz      .seed
        mov     di, ax
        lodsw
        mov     cx, ax
        rep     movsb
        jmp     .next
.seed:  xor     ax, ax                  ; dx = the timer
        int     1ah
        add     [es:SEED], dx
.start: pop     ds
        push    ds
        pop     es
        push    bx                      ; the game starts at 0000h
        xor     ax, ax
        push    ax
        retf

finished:
        mov     ax, cs
        mov     ds, ax
        cli
        mov     ss, ax
        mov     sp, stack_top
        sti
        mov     ah, 4dh                 ; pass on the exit code
        int     21h
        mov     ah, 4ch
        int     21h

; The address, the size, and the patched bytes
patches:
        dw      0180h, 8
        db      0c6h, 06h, 84h, 09h, 2  ; mov byte [984h], 2
        db      0e9h
        dw      03a6h - 0188h
        dw      5457h, 3
        db      0e9h
        dw      5466h - 545ah
        dw      5533h, 3
        db      0e9h
        dw      5ab2h - 5536h
        dw      0d60eh, 3
        db      0e9h
        dw      0d6beh - 0d611h
        dw      0

exe:    db      "T.EXE", 0
tail:   db      0, 13
block:  dw      0                       ; environment: ours
        dw      tail, 0
        dw      5ch, 0
        dw      6ch, 0
        dd      0                       ; the game's SS:SP
        dd      0                       ; the game's CS:IP
        times 256 db 0
stack_top:
end:
