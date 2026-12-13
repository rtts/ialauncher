; Same fix as games/Skunny - Lost in Space/patches/sbfix.asm

        org     100h

        cld
        mov     si, files
next:   lodsw                           ; file name
        test    ax, ax
        jz      done
        mov     dx, ax
        mov     ax, 3d01h               ; open for writing
        int     21h
        mov     bx, ax                  ; file handle
        lodsw                           ; offset of the 10h
        mov     dx, ax
        lodsw
        mov     cx, ax
        jc      next
        mov     ax, 4200h               ; move to it
        int     21h
        mov     ah, 40h                 ; write 20h
        mov     cx, 1
        mov     dx, fix
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
        jmp     next
done:   ret

files:  dw      desert
        dd      10674h
        dw      raid
        dd      12f8ah
        dw      0
desert: db      "DESERT.EXE", 0
raid:   db      "RAID.EXE", 0
fix:    db      20h
