; Skip the retina scan

        org     100h

        mov     ax, 3d01h
        mov     dx, fname
        int     21h
        jc      done
        xchg    bx, ax
        mov     dx, 03bah
        mov     cx, check - question
        mov     si, question
        call    write
        mov     dx, 047bh
        mov     cx, fname - check
        mov     si, check
        call    write
        mov     ah, 3eh
        int     21h
done:   ret

write:  push    cx
        xor     cx, cx
        mov     ax, 4200h
        int     21h
        pop     cx
        mov     dx, si
        mov     ah, 40h
        int     21h
        ret

question:
        db      58h ^ 2, 0e9h ^ 1, 066h, 066h, 0d8h ^ 10h, 00h ^ 0fh
check:  db      66h ^ 9, 0c0h, 06eh, 67h ^ 4
fname:  db      "SOLBASE.DAT", 0
