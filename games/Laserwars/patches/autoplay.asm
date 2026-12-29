        org     100h

MENU            equ     0a84h
START_GAME      equ     0a9ah
MENU_CHOICE     equ     9a0ch
GREEN_LIGHT     equ     2
PLAYER          equ     90f8h
COMPUTER        equ     9675h
GRID            equ     9861h
RANDOM          equ     98edh
GAME_OVER       equ     0a1a6h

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
        dw      MENU, .player - $ - 4
        db      0c6h, 06h
        dw      MENU_CHOICE
        db      GREEN_LIGHT
        db      0ebh, START_GAME - MENU - 7
.player:
        dw      PLAYER, .grid - $ - 4
        db      0e9h
        dw      COMPUTER - PLAYER - 3
.grid:  dw      GRID, .over - $ - 4
        db      0e9h
        dw      RANDOM - GRID - 3
.over:  dw      GAME_OVER, .end - $ - 4
        int     0
.end:

exe:    db      "LASERWAR.EXE", 0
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
