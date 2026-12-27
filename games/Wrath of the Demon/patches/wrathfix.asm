; Repair the flipped bit in WRATH1.DAT that garbles the third intro scene.

        org     100h

        mov     ax, 3d01h
        mov     dx, fname
        int     21h
        jc      done
        xchg    bx, ax
        mov     ax, 4200h
        mov     cx, 1
        mov     dx, 09abh
        int     21h
        mov     ah, 40h
        mov     cx, 1
        mov     dx, fixed
        int     21h
        mov     ah, 3eh
        int     21h
done:   ret

fixed:  db      21h
fname:  db      "WRATH1.DAT", 0
