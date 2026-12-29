        org     100h

MAIN_MENU       equ     01b9h
QUICK_START     equ     3
WIZARDS_MENU    equ     027ch
DEMO            equ     1
GAME_OVER       equ     0911h
QUIT            equ     030eh
MENU            equ     2b6bh
BLANK_SCREEN    equ     2d8dh
RANDOMIZE       equ     5001h
TIME            equ     5012h

        cld
        mov     sp, stack_top
        mov     bx, (end - $$ + 100h + 15) / 16
        mov     ah, 4ah
        int     21h
        mov     [block + 4], cs
        mov     [block + 8], cs
        mov     [block + 12], cs
        mov     ax, 4b01h
        mov     dx, exe
        mov     bx, block
        int     21h
        jc      exit
        mov     ah, 62h
        int     21h
        mov     es, bx
        mov     word [es:0ah], finished
        mov     [es:0ch], cs
        cmp     byte [80h], 2
        jb      .run
        cmp     byte [82h], '1'
        jne     .run
        lea     ax, [bx + 10h]
        mov     es, ax
        mov     si, patches
.patch: lodsw
        mov     di, ax
        lodsw
        mov     cx, ax
        rep     movsb
        cmp     si, patches.end
        jb      .patch
.run:   mov     ds, bx
        mov     es, bx
        cli
        mov     ss, [cs:block + 16]
        mov     sp, [cs:block + 14]
        sti
        jmp     far [cs:block + 18]

finished:
        mov     ax, cs
        mov     ds, ax
        cli
        mov     ss, ax
        mov     sp, stack_top
        sti
exit:   mov     ah, 4ch
        int     21h

patches:
        dw      MAIN_MENU, .wizards - $ - 4
        mov     al, QUICK_START
.wizards:
        dw      WIZARDS_MENU, .over - $ - 4
        mov     al, DEMO
.over:  dw      GAME_OVER, .menu - $ - 4
        db      0e9h
        dw      QUIT - GAME_OVER - 3
.menu:  dw      MENU, .end - $ - 4
.code:  db      0e8h
        dw      TIME - MENU - ($ + 2 - .code)
        push    ax
        db      0e8h
        dw      RANDOMIZE - MENU - ($ + 2 - .code)
        pop     ax
        db      0e8h
        dw      BLANK_SCREEN - MENU - ($ + 2 - .code)
        mov     al, [bp + 6]
        pop     di
        pop     si
        leave
        ret     4
.end:

exe:    db      "MORKIN2.EXE", 0
tail:   db      0, 13
block:  dw      0
        dw      tail, 0
        dw      5ch, 0
        dw      6ch, 0
        dd      0
        dd      0
        times 256 db 0
stack_top:
end:
