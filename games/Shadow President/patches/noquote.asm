; Skip copy protection in Shadow President.
;
; At startup, the game shows a quote from the manual and asks for the
; last name of who said it. SHADOW.EXE uses .RTLink/Plus overlays, and
; the code of the screen lives in overlay 1, which starts at 42530h in
; the file. Calls to it go through thunks in segment 28a2h.
;
; The answer is kept in a word that starts out as 82. A right answer
; subtracts 69 from it, leaving 13. Later on, overlay 1 checks the
; word in a roundabout way. If it is still 82, the game asks again,
; and then prints "PROTECTION FAILED! One month demo activated...". If
; it is 13, the game goes on as normal.
;
; The patch starts the word at 13 instead of 82, and jumps over the
; call that shows the screen:
;
;     original                             patched
;
;     571e mov word [es:74h], 52h          571e mov word [es:74h], 0dh
;     ...                                  ...
;     5758 call 28a2h:0c8h                 5758 jmp short 575dh
;                                          575a db 0, 0a2h, 28h
;     575d mov word [bp-0ah], 0            575d mov word [bp-0ah], 0
;
; The segment of the far call gets relocated when the game loads, so
; the patch leaves those bytes as they are. The game still compares
; the name it never asked for, but only a right answer changes the
; word.

        org     100h

        mov     ax, 3d01h               ; open for writing
        mov     dx, exe
        int     21h
        jc      done
        mov     bx, ax
        mov     ax, 4200h               ; move to the start value
        xor     cx, cx
        mov     dx, 5723h
        int     21h
        mov     ah, 40h                 ; make it 13
        mov     cx, 1
        mov     dx, right
        int     21h
        mov     ax, 4200h               ; move to the call
        xor     cx, cx
        mov     dx, 5758h
        int     21h
        mov     ah, 40h                 ; jump over it
        mov     cx, 2
        mov     dx, skip
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

exe:    db      "SHADOW.EXE", 0
right:  db      0dh
skip:   jmp     short $+5
