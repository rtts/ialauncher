; Fix music in Pizza Connection.
;
; The game plays its music through SOUND.COM, the FM driver, and its
; sound effects through SOUND\SOUND.DRV, a CT-VOICE driver. One flag
; at 67105h enables both. The function that starts the drivers clears
; it when any step fails:
;
;     48721:  call    54604h                  ; find the FM driver
;     48726:  test    eax, eax
;     48728:  jne     48732h
;     4872a:  mov     byte [67105h], 0        ; no sound at all
;     48731:  ret
;     ...
;     48797:  call    54b13h                  ; initialize the voice driver
;     4879c:  test    eax, eax
;     4879e:  jne     4872ah
;
; This CT-VOICE driver, version 4.01, is a front end for CTMMSYS.SYS,
; which DOSBox does not have, so its initialization always fails. Set
; the flag to 1 instead of 0, so the music still plays. The sound
; effects stay silent.
;
;     original                             patched
;
;     4872a c6 05 05 71 06 00 00           4872a c6 05 05 71 06 00 01
;           mov  byte [67105h], 0                mov  byte [67105h], 1
;
; Only the last byte, at 4872ah + 6, changes. The code object starts
; at file offset 15c00h.

        org     100h

offset  equ     15c00h + 4872ah + 6 - 10000h

        mov     ax, 3d02h               ; open for reading and writing
        mov     dx, exe
        int     21h
        jc      done
        mov     bx, ax
        mov     ax, 4200h               ; move to the flag's new value
        mov     cx, offset >> 16
        mov     dx, offset & 0ffffh
        int     21h
        mov     ah, 40h                 ; keep the sound enabled
        mov     cx, 1
        mov     dx, enabled
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

exe:    db      "PC.EXE", 0
enabled: db     1
