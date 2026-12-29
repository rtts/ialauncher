        org     100h

OFFSET  equ     2961dh

        mov     ax, 3d02h
        mov     dx, exe
        int     21h
        jc      .exit
        mov     bx, ax
        mov     ax, 4200h
        mov     cx, OFFSET >> 16
        mov     dx, OFFSET & 0ffffh
        int     21h
        mov     dx, menu
        cmp     byte [82h], '1'
        jne     .write
        mov     dx, visual
.write: mov     ah, 40h
        mov     cx, 5
        int     21h
.exit:  mov     ax, 4c00h
        int     21h

exe:    db      "PANIC.EXE", 0
menu:   db      0e8h, 52h, 3ch, 0, 0
visual: db      0b8h, 2, 0, 0, 0
