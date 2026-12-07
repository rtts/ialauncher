; Fix the broken Road Runner demo.
;
; Pressing D in the menu shows "LOADING DEMO" and loads DEMOKEYS.BUF,
; a recording of keypresses, but the game ignores the recording: Road
; Runner stands still until the coyote has caught it five times. The
; demo has been broken since the game came out in 1989.
;
; ROAD.EXE is packed with EXEPACK; in the unpacked program, all code
; and data are in one segment. The game loop reads a key at b734 by
; calling 56ab, which asks the BIOS. Starting the demo sets the demo
; mode at 56d4 to 1 (0 is off, 2 is recording), and the routine at
; 510d would then replace the key just read with the next one from the
; recording. Any real key, or the end of the recording, stops the demo
; and returns F9, which goes back to the menu. But nothing calls 510d.
;
; The patch puts a stub that does call it into the routine at 50a9,
; which turned on recording and is never called either, and makes the
; game loop call the stub. The patched bytes are stored as they are in
; the packed file, at 2c0f and 7d3f.
;
;     original                          patched
;
;     50a9 cmp  byte [cs:56d4], 2       50a9 call 56ab   ; read a key
;     50af je   50c5                    50ac cmp  byte [cs:56d4], 1
;     50b1 mov  byte [cs:56d4], 2       50b2 je   50b5   ; demo?
;     50b7 mov  word [cs:51a9], 0       50b4 ret
;                                       50b5 jmp  510d   ; play it
;
;     b734 call 56ab                    b734 call 50a9

        org     100h

        mov     ax, 3d01h               ; open for writing
        mov     dx, exe
        int     21h
        jc      done
        mov     bx, ax                  ; file handle
        mov     ax, 4200h               ; move to the unused code
        xor     cx, cx
        mov     dx, 2c0fh
        int     21h
        mov     ah, 40h                 ; write the stub
        mov     cx, stublen
        mov     dx, stub
        int     21h
        mov     ax, 4200h               ; move to the game loop's call
        xor     cx, cx
        mov     dx, 7d3fh
        int     21h
        mov     ah, 40h                 ; call the stub instead
        mov     cx, 3
        mov     dx, newcall
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

exe:    db      "ROAD.EXE", 0
stub:   db      0e8h, 0ffh, 05h         ; call 56ab
        db      2eh, 80h, 3eh, 0d4h, 56h, 1 ; cmp byte [cs:56d4], 1
        db      74h, 1                  ; je 50b5
        db      0c3h                    ; ret
        db      0e9h, 55h, 0            ; jmp 510d
stublen equ     $ - stub
newcall: db     0e8h, 72h, 99h          ; call 50a9
