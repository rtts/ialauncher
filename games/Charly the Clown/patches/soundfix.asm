        org     100h

SEGMENT_6       equ     25f00h
USE_HEAP        equ     SEGMENT_6 + 3266h
TWO_NOPS        equ     9090h

        mov     ax, 3d01h
        mov     dx, exe
        int     21h
        jc      .exit
        mov     bx, ax
        mov     ax, 4200h
        mov     cx, USE_HEAP >> 16
        mov     dx, USE_HEAP & 0ffffh
        int     21h
        mov     ah, 40h
        mov     cx, nops.end - nops
        mov     dx, nops
        int     21h
        mov     ah, 3eh
        int     21h
.exit:  ret

nops:   dw      TWO_NOPS
.end:

exe:    db      "START.EXE", 0
