; Show the Team Suzuki demo without the menu
;
; After the title screen and the credits, the game shows a race in the
; background of its main menu. Three instructions put the menu and the
; mouse cursor on top of it. The cursor is drawn when the screen is
; flipped, if [10c9h] isn't 0. This loader changes them:
;
;     original                          patched
;
;     014c mov  word [10c9h], 1         014c mov  word [10c9h], 0
;     01f1 call 20a4h                   01f1 nop (3x)
;     0228 call 20a4h                   0228 nop (3x)
;
; The routine at 20a4h also handles the clicks, so the invisible
; buttons don't do anything. Ctrl+Escape still quits the game.
;
; The loader loads SUZUKI.EXE with DOS function 4B01h (load but don't
; run), patches it in memory and jumps to its entry point. It stays in
; memory as the parent.

        org     100h

CURSOR  equ     14ch
MENU1   equ     1f1h
MENU2   equ     228h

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
        add     bx, 10h                 ; es = the game's code segment
        mov     es, bx
        cmp     word [es:CURSOR + 2], 10c9h ; only patch the version we know
        jne     .run
        cmp     word [es:MENU1 + 1], 20a4h - (MENU1 + 3)
        jne     .run
        cmp     word [es:MENU2 + 1], 20a4h - (MENU2 + 3)
        jne     .run
        mov     word [es:CURSOR + 4], 0
        mov     word [es:MENU1], 9090h
        mov     byte [es:MENU1 + 2], 90h
        mov     word [es:MENU2], 9090h
        mov     byte [es:MENU2 + 2], 90h
.run:   sub     bx, 10h
        mov     ds, bx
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
        mov     ah, 4dh
        int     21h
        mov     ah, 4ch
        int     21h

exe:    db      "SUZUKI.EXE", 0
tail:   db      0, 13
block:  dw      0
        dw      tail, 0
        dw      5ch, 0
        dw      6ch, 0
        dd      0                       ; the game's SS:SP
        dd      0                       ; the game's CS:IP
        times 256 db 0
stack_top:
end:
