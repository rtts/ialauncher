        org     100h

REGISTERED      equ     1

        mov     ax, 3d01h
        mov     dx, dat
        int     21h
        jc      .exit
        mov     bx, ax
        mov     ah, 40h
        mov     cx, flag.end - flag
        mov     dx, flag
        int     21h
        mov     ah, 3eh
        int     21h
.exit:  ret

flag:   db      REGISTERED
.end:

dat:    db      "FF2.DAT", 0
