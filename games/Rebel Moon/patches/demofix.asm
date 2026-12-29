        org     100h

        mov     ax, 3d02h
        mov     dx, exe
        int     21h
        jc      done
        mov     bx, ax
        mov     si, patches
next:   lodsw
        mov     dx, ax
        lodsw
        mov     cx, ax
        jcxz    close
        mov     ax, 4200h
        int     21h
        lodsw
        mov     cx, ax
        mov     dx, si
        add     si, cx
        mov     ah, 40h
        int     21h
        jmp     next
close:  mov     ah, 3eh
        int     21h
done:   ret

exe:    db      "REBMOON.EXE", 0

patches:
        dd      1fe3dh
        dw      5
        times 5 nop

        dd      4f005h
        dw      4
        dd      5 * 140

        dd      4f086h
        dw      4
        dd      5 * 140

        dd      0
