; Show the title screen of The Amazing Spider-Man without the menu.
;
; The title loop draws the title screen, then a black box with the
; four menu lines on top of it, and waits for a key. When no key is
; pressed, it alternates between the title screen and the high score
; table. Replace the calls that draw the box and the menu lines with
; nops, so the title art stays visible. The keys still work as before.
;
;     file offset   original                patched
;
;     0x2d1f9       call 0x2b74 (box)       nop nop nop
;     0x2d20c       call 0x2b74 (box)       nop nop nop
;     0x2d21f       call 0x2b74 (box)       nop nop nop
;     0x2d22b       call 0x2a1b (line)      nop nop nop

        org     100h

        mov     ax, 3d01h               ; open, write only
        mov     dx, fname
        int     21h
        jc      done
        xchg    bx, ax                  ; bx = file handle
        mov     si, offsets
next:   lodsw                           ; dx = offset low word
        xchg    dx, ax
        mov     cx, 2                   ; cx = offset high word
        mov     ax, 4200h               ; seek from the start
        int     21h
        mov     ah, 40h                 ; write
        mov     cx, 3
        mov     dx, nops
        int     21h
        cmp     si, offsets.end
        jb      next
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

offsets:
        dw      0d1f9h, 0d20ch, 0d21fh, 0d22bh
.end:
nops:   db      90h, 90h, 90h
fname:  db      "SPIDEY.EXE", 0
