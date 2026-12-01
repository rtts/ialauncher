; Skip copy protection in Operation Harrier.
;
; HARRIER.EXE in the archive is a cracked version that not only skips
; the copy protection, but the whole attract loop: title, credits and
; high scores. For the longest time, I thought this game simply had no
; title screen. HARRIER.EX_ is the original.
;
; The code that calls the copy protection is hidden inside the routine
; that clears the screen. This patch makes it skip that call:
;
;     original                             patched
;
;     819d cmp si, 0x7b0                   819d cmp si, 0x7b0
;     81a1 jnz 0x81a6                      81a1 jmp short 0x81a6
;     81a3 call 0x9ca0  ; code wheel       81a3 call 0x9ca0
;     81a6 ...                             81a6 ...
;
; Only the opcode changes: 0x75 (jnz) becomes 0xeb (jmp short). The
; code starts after the 0x200-byte header, so it's at offset 0x83a1 of
; the file. Run it on a copy of HARRIER.EX_ named HARRIER.EXE.

        org     100h

        mov     ax, 3d01h               ; open for writing
        mov     dx, fname
        int     21h
        mov     bx, ax                  ; file handle
        mov     ax, 4200h               ; seek from the start
        xor     cx, cx
        mov     dx, 83a1h
        int     21h
        mov     ah, 40h                 ; write
        mov     cx, 1
        mov     dx, patch
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
        ret

fname:  db      "HARRIER.EXE", 0
patch:  db      0ebh
