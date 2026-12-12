; Switch title screen to scenario picker
;
; The title screen only listens to the mouse, so autotype can't get
; past it. SIMCITY.EXE has a switch, /A, that skips the title screen
; and starts a new city instead. The scenario picker that the title
; screen leads to does listen to the keyboard: 1 to 8 pick a scenario.
; 5 is Tokyo, the attack of Godzilla.
;
; The patch makes /A open the scenario picker. It also has to start
; the music, because the title screen does that, and it's the only
; tune in the game: it plays on the title screen and loops from there.
;
;     original                          patched
;
;     022e cmp  byte [bp-2ch], 0 ; /A?  022e xor  ax, ax
;     0232 jnz  025fh  ; new city       0230 mov  [2956h], al
;     0234 xor  ax, ax                  0233 push ax
;     0236 mov  [2956h], al             0234 call 23a5h:0e02h ; music
;     0239 push ax                      0239 pop  bx
;     023a call 23a5h:0e02h ; music     023a cmp  byte [bp-2ch], 0
;     023f pop  bx                      023e jnz  029fh ; scenario
;     0240 call 12c3h:0054h ; title     0240 call 12c3h:0054h
;     ...                               ...
;     029f call 1ecah:0a46h ; scenario  029f call 1ecah:0a46h
;     ...                               ...
;     02a8 jmp  0234h ; title again     02a8 jmp  022eh
;     ...                               ...
;     0637 jmp  0234h ; title again     0637 jmp  022eh
;
; The call to the music moved, so its entry in the relocation table
; moves with it. Without /A, the game starts at the title screen as
; before.

        org     100h

header  equ     3200h                   ; size of the EXE header

        mov     ax, 3d01h               ; open for writing
        mov     dx, exe
        int     21h
        jc      done
        mov     bx, ax
        mov     si, changes
next:   mov     ax, 4200h               ; move to the next change
        xor     cx, cx
        mov     dx, [si]
        int     21h
        mov     ah, 40h                 ; make it
        mov     cx, [si + 2]
        mov     dx, [si + 4]
        int     21h
        add     si, 6
        cmp     si, changes_end
        jb      next
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

exe:    db      "SIMCITY.EXE", 0

changes:
        dw      header + 22eh, start.end - start, section.start.start
        dw      header + 2a8h, again1.end - again1, section.again1.start
        dw      header + 637h, again2.end - again2, section.again2.start
        dw      9eh, 4, reloc
changes_end:

reloc:  dw      237h, 0                 ; the segment of the call to the music

        section start follows=.text vstart=22eh

start:  xor     ax, ax
        mov     [2956h], al
        push    ax
        call    23a5h:0e02h             ; start the music
        pop     bx
        cmp     byte [bp - 2ch], 0      ; /A?
        jnz     short 29fh              ; open the scenario picker
.end:

        section again1 follows=start vstart=2a8h

again1: jmp     short 22eh
.end:

        section again2 follows=again1 vstart=637h

again2: jmp     near 22eh
.end:
