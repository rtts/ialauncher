; Make RALLYE.EXE replay the best lap of the current track.
;
; VALIKKO.EXE, the main menu, writes the settings of the next race to
; GAME.DTA, and RALLY.BAT then runs RALLYE.EXE, which reads them. The
; menu's "View best lap" item sets the byte at 0x36 to 1, so that
; RALLYE.EXE replays BESTx.DTA (x is the track, A to O) instead of
; reading the keyboard, and starts over at the end of the lap.
;
; Set that byte, so RALLYE.EXE can be run on its own.
;
;     file offset   original    patched
;
;     0x36          0           1

        org     100h

        mov     ax, 3d01h               ; open, write only
        mov     dx, fname
        int     21h
        jc      done
        xchg    bx, ax                  ; bx = file handle
        mov     ax, 4200h               ; seek from the start
        xor     cx, cx
        mov     dx, 36h
        int     21h
        mov     ah, 40h                 ; write
        mov     cx, 1
        mov     dx, one
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

one:    db      1
fname:  db      "GAME.DTA", 0
