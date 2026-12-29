        org     100h

HEADER          equ     1000h
FLIP            equ     8801h
FLIPPED         equ     8826h
RELOCATED       equ     8821h
PAGE_NUMBER     equ     5a0h
CRTC            equ     3d4h
START_HIGH      equ     0ch
STATUS_LOW      equ     0dah
RETRACE         equ     8

        mov     ax, 3d01h
        mov     dx, exe
        int     21h
        jc      .exit
        mov     bx, ax
        mov     ax, 4200h
        xor     cx, cx
        mov     dx, HEADER + FLIP
        int     21h
        mov     ah, 40h
        mov     cx, flip.end - flip
        mov     dx, flip
        int     21h
        mov     ah, 3eh
        int     21h
.exit:  ret

flip:   mov     dx, CRTC
        mov     ah, [PAGE_NUMBER]
        mov     cl, 5
        shl     ah, cl
        mov     al, START_HIGH
        out     dx, ax
        mov     dl, STATUS_LOW
.shown: in      al, dx
        test    al, RETRACE
        jnz     .shown
.wait:  in      al, dx
        test    al, RETRACE
        jz      .wait
        jmp     short $ + FLIPPED - FLIP - ($ - flip)
.end:
%if FLIP + (flip.end - flip) > RELOCATED
%error "overlaps a relocated address"
%endif

exe:    db      "BILL.EXE", 0
