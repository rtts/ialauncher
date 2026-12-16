; Play the demo with sound
;
; Super Ball! mutes the demo on purpose. When a game starts, _MAIN
; sets _SOUND_ON to 0 for the demo, and to _SOUND_TOGGLE (what the S
; key last chose, 1 at first) otherwise:
;
;     original                          patched
;
;     0c13  cmp  byte [85f0h], 0        0c13  cmp  byte [85f0h], 0
;     0c18  jz   0c21h                  0c18  jmp  0c21h
;     0c1a  mov  byte [82c1h], 0        0c1a  mov  byte [82c1h], 0
;     0c1f  jmp  0c27h                  0c1f  jmp  0c27h
;     0c21  mov  al, [85f1h]            0c21  mov  al, [85f1h]
;     0c24  mov  [82c1h], al            0c24  mov  [82c1h], al
;
; So now the demo sounds like the game. The names come from the Turbo
; Debugger symbols conveniently left at the end of SB.EXE.

        org     100h

offset  equ     200h + 0c18h

        mov     ax, 3d01h               ; open for writing
        mov     dx, exe
        int     21h
        jc      done
        mov     bx, ax
        mov     ax, 4200h               ; move to the jz
        xor     cx, cx
        mov     dx, offset
        int     21h
        mov     ah, 40h                 ; make it a jmp
        mov     cx, 1
        mov     dx, jump
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

exe:    db      "SB.EXE", 0
jump:   db      0ebh
