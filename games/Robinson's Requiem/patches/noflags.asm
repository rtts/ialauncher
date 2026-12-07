; Choose English automatically
;
; Normally, the game shows four flags and waits for the player to pick
; a language. A click on the British flag puts 1 in variable 0e68, and
; the script then sets the language from that number. Replace the flag
; screen in the script MAIN.IO with those same two steps. Don't set
; only the language, because the films use 0e68 to choose the language
; of the voices.
;
; MAIN.IO is on the CD, so change the CD image before it's mounted.
;
;     original                          patched
;
;     479d if   1                       479d if   1
;     47a0 jz   47e9                    47a0 jz   47e9
;     47a4 show flags.IO                47a4 [0e68] = 1
;          ...                          47aa jmp  47e9
;     47e9 switch [0e68]                47e9 switch [0e68]

        org     100h

        mov     ax, 3d01h               ; open for writing
        mov     dx, image
        int     21h
        jc      done
        mov     bx, ax                  ; file handle
        mov     ax, 4200h               ; move to the flag screen
        mov     cx, 1038h
        mov     dx, 0ac24h
        int     21h
        mov     ah, 40h                 ; write the new start of the screen
        mov     cx, patchlen
        mov     dx, patch
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

image:  db      "CD\ROBIN.BIN", 0
patch:  db      1eh, 0, 1, 6, 68h, 0eh  ; [0e68] = 1
        db      0ah, 3bh, 0, 0          ; jmp 47e9
patchlen equ    $ - patch
