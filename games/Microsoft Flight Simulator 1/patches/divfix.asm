; Fix the garbled out-the-window view in Flight Simulator 1.05.
;
; The 3D projection divides with idiv bx, and the game installs its own
; divide error handler that saturates the quotient to 7fffh with the sign
; of dx xor bx. On the 8088, a divide error returns to the instruction after
; the div. On the 386 and up, which is what DOSBox emulates, it returns to
; the div itself, which then runs again on the clobbered ax and produces
; garbage. The patch makes the handler skip the 2-byte div like an 8088:
;
;     original                             patched
;
;     4dc6 mov ax, dx                      4dc6 xor dx, bx
;     4dc8 xor ax, bx                      4dc8 pop ax
;     4dca mov ax, 0x7fff                  4dc9 inc ax
;     4dcd jns 0x4dd1                      4dca inc ax
;     4dcf neg ax                          4dcb push ax
;     4dd1 sti                             4dcc xchg ax, dx
;     4dd2 iret                            4dcd cwd
;                                          4dce xchg ax, dx
;                                          4dcf xor ax, 0x7fff
;                                          4dd2 iret
;
; Negative overflows now give 8000h instead of 8001h, and dx is clobbered,
; but the code after each idiv overwrites dx anyway. The sti was redundant,
; because iret restores the interrupt flag.
;
; The code segment starts at offset 0xe03 of the disk image, so the handler
; is at offset 0x5bc9 of FS105.IMG.

        org     100h

        mov     ax, 3d01h               ; open for writing
        mov     dx, fname
        int     21h
        mov     bx, ax                  ; file handle
        mov     ax, 4200h               ; seek from the start
        xor     cx, cx
        mov     dx, 5bc9h
        int     21h
        mov     ah, 40h                 ; write
        mov     cx, 13
        mov     dx, patch
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
        ret

fname:  db      "FS105.IMG", 0
patch:  db      33h, 0d3h, 58h, 40h, 40h, 50h, 92h, 99h, 92h, 35h, 0ffh, 7fh, 0cfh
