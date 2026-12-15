; Enable sound in demo
;
; SWW.EXE is a Borland C++ program with a 1200h byte header, so its
; code at offset X is at file offset 1200h + X. The game's sound flag
; is at 1eeah in the data segment, and S toggles it. Before the demo
; starts, the game remembers the flag, and turns the sound off:
;
;            before                     after
;     6b5f:  mov   byte [453h], 1       mov   byte [453h], 1
;     6b64:  mov   al, [1eeah]          mov   al, [1eeah]
;     6b67:  mov   [454h], al           mov   [454h], al
;     6b6a:  mov   byte [1eeah], 0      nop
;     6b6b:                             nop
;     6b6c:                             nop
;     6b6d:                             nop
;     6b6e:                             nop
;     6b6f:  push  0                    push  0

        org     100h

offset  equ     1200h + 6b6ah

        mov     ax, 3d01h               ; open for writing
        mov     dx, exe
        int     21h
        jc      done
        xchg    bx, ax                  ; bx = file handle
        mov     ax, 4200h               ; seek to the instruction
        xor     cx, cx
        mov     dx, offset
        int     21h
        mov     ah, 40h                 ; replace it with nops
        mov     cx, 5
        mov     dx, nops
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

exe:    db      "SWW.EXE", 0
nops:   db      90h, 90h, 90h, 90h, 90h
