; Make the ship indestructible
;
; SPACESTR.COM is a loader for SPACESTR.SPI, an image of the original
; booter disk: a table of the sectors, followed by the sectors
; themselves from file offset 408h on. The game is loaded at segment
; 100h, so its code at offset X is at file offset 408h + X.
;
; There are two ways for the ship to die, and both call the routine
; that blows it up and takes away a life:
;
;     11c5:  call    2290h                   ; a bomb hits the ship
;     15bf:  call    2290h                   ; an enemy dives into it
;     ...
;     2290:  push    ds                      ; patched: ret
;
; In the demo, the computer steers the ship by coin flips (0d82), so
; it gets hit within seconds, and the demo spends more time on
; explosions than on the game.
;
; I hope you enjoy watching it as much as I had patching it!

        org     100h

offset  equ     408h + 2290h

        mov     ax, 3d01h               ; open for writing
        mov     dx, fname
        int     21h
        jc      done
        xchg    bx, ax                  ; bx = file handle
        mov     ax, 4200h               ; seek to the routine
        mov     cx, offset >> 16
        mov     dx, offset & 0ffffh
        int     21h
        mov     ah, 40h                 ; return right away
        mov     cx, 1
        mov     dx, ret_
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

ret_:   db      0c3h
fname:  db      "SPACESTR.SPI", 0
