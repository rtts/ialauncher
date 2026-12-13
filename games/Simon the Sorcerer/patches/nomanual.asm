; Skip copy protection
;
; Before the title, the game says "Copy protection follows. Please
; consult the manual." and then asks which compass point a symbol from
; the manual appears at. Both screens are part of the game's script,
; which RUNVGA.EXE interprets. The script is made of subroutines of
; lines, and a condition that fails skips the rest of its line.
;
; The copy protection is subroutine 2924 in TABLES05, which the game
; calls as long as bit 80h is clear. Its first line shows the screens
; and ends the game if the answer is wrong, its second line sets bit
; 80h, and the third goes on to the intro:
;
;     1ac6 loadZone 1                   1ac6 loadZone 1
;          loadZone 2                        loadZone 2
;          freezeZones                       freezeZones
;          bSet 4fh                          bSet 4fh
;          picture, text boxes, and
;          "Copy protection follows."
;          let var 100, 200                  let var 100, 200
;          animate, waitSync, picture
;          call 2925 (the compass)
;          picture
;          unlockZones                       unlockZones
;          bSet 87h                          bSet 87h
;                                            let var 86h, 3
;          if var 86h is not 3:              if bit 80h is set:
;          bClear 87h, end the game          (it isn't, so stop here)
;     1b20 playTune 7                   1b20 playTune 7
;          loadStrings 1                     loadStrings 1
;          bSet 80h                          bSet 80h
;
; The patch keeps what the first line does to the game's state, and
; leaves it as a right answer would. The rest of the line is filled
; with "done", which never runs. The zones matter: without them, the
; intro plays on a black screen without its room.

        org     100h

        mov     ax, 3d01h               ; open for writing
        mov     dx, tables
        int     21h
        jc      done
        mov     bx, ax
        mov     ax, 4200h               ; move to the first line
        xor     cx, cx
        mov     dx, 1ac6h
        int     21h
        mov     ah, 40h                 ; replace it
        mov     cx, line_end - line
        mov     dx, line
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

tables: db      "TABLES05", 0

line:   db      61h, 0, 1               ; loadZone 1
        db      61h, 0, 2               ; loadZone 2
        db      8ah                     ; freezeZones
        db      99h, 4fh                ; bSet 4fh
        db      2ah, 64h, 0, 0c8h       ; let var 100, 200
        db      0b0h                    ; unlockZones
        db      99h, 87h                ; bSet 87h
        db      2ah, 86h, 0, 3          ; let var 86h, 3
        db      9ch, 80h                ; if bit 80h is set
        times   89 - ($ - line) db 45h  ; done
line_end:
