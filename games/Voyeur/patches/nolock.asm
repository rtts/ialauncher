; Start Voyeur without having to enter the code
;
; VOYEUR.EXE runs from the CD, so it can't be patched on disk. This
; loads it, patches it in memory, and then runs it.
;
; The function DoLock reads VOYEUR.DAT, shows the keypad until the
; right code has been entered, writes the date of this play to
; VOYEUR.DAT, cleans up, and returns 1. The patch jumps from the
; reading to the writing, as if the right code has been entered:
;
;     original                          patched
;
;     0751:02e8 lea ax, [bp-79h]        0751:02e8 jmp 0791h

        org     100h

DOLOCK  equ     751h                    ; the segment of DoLock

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
        lea     ax, [bx + 10h + DOLOCK]
        mov     es, ax
        mov     si, original
        mov     di, 2e8h
        mov     cx, 6
        repe    cmpsb
        jne     .run                    ; only patch the version we know
        mov     si, patch
        mov     di, 2e8h
        mov     cx, 3
        rep     movsb
.run:   mov     ds, bx
        mov     es, bx
        cli
        mov     ss, [cs:block + 16]
        mov     sp, [cs:block + 14]
        sti
        jmp     far [cs:block + 18]

fail:   mov     ax, 4c01h
        int     21h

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

original:
        db      8dh, 46h, 87h           ; lea ax, [bp-79h]
        db      8ch, 56h, 0eah          ; mov [bp-16h], ss
patch:  db      0e9h                    ; jmp 0791h
        dw      791h - 2ebh

exe:    db      "D:\VOYEUR\VOYEUR.EXE", 0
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
