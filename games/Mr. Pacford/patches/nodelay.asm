; Skip the delay in the unregistered version of Mr Pacford.
;
; Before the title screen, the game prints a message and then shows
; DELAYSCN.PCX for 30 seconds. The message contains: "If you debug the
; code to remove the delay, please could you keep the changed version
; for personal use only". Challenge accepted!
;
;     original                             patched
;
;     5a9b push ds          ; message      5a9b jmp  5b54
;     5a9c mov  ax, 2a7h
;     ...
;     5b4f call 0000:221a   ; getch
;     5b54 mov  byte [d655h], 1            5b54 mov  byte [d655h], 1
;     ...
;     5ef7 mov  ax, 7530h   ; 30 seconds   5ef7 mov  ax, 0
;     5efa push ax                         5efa push ax
;     5efb call 0000:1c47   ; delay        5efb call 0000:1c47
;
; The code starts after the 0c00h byte header of MRPAC.EXE.

        org     100h

        mov     ax, 3d02h               ; open for reading and writing
        mov     dx, exe
        int     21h
        jc      done
        mov     bx, ax
        mov     ax, 4200h               ; move to the message
        xor     cx, cx
        mov     dx, 0c00h + 5a9bh
        int     21h
        mov     ah, 40h                 ; jump over it
        mov     cx, 3
        mov     dx, jump
        int     21h
        mov     ax, 4200h               ; move to the milliseconds
        xor     cx, cx
        mov     dx, 0c00h + 5ef8h
        int     21h
        mov     ah, 40h                 ; replace them
        mov     cx, 2
        mov     dx, delay
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

exe:    db      "MRPAC.EXE", 0
jump:   db      0e9h
        dw      5b54h - (5a9bh + 3)
delay:  dw      0
