        org     100h

        mov     ax, 3d01h
        mov     dx, file
        int     21h
        xchg    bx, ax
        mov     si, offsets
.next:  lodsw
        xchg    dx, ax
        xor     cx, cx
        mov     ax, 4200h
        int     21h
        inc     cx
        mov     dx, unused_register
        mov     ah, 40h
        int     21h
        cmp     si, offsets.end
        jne     .next
        ret

offsets:
        dw      4a3bh, 4e61h, 4ec5h, 51beh
.end:
unused_register:
        db      0bfh
file:   db      "GOLD_EGA.OVL", 0
