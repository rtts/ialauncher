; Skip copy protection in Once Upon a Time.
;
; At startup, the game shows an animal and asks to click the symbol
; for it on the page of the manual with the screen's colour. A wrong
; answer rather harshly reboots the computer. The check already skips
; itself when the word at [0x3ed6] is 5 or 7. The patch makes the
; first comparison always equal, so the check always skips itself:
;
;     original                             patched
;
;     72b0 cmp word [0x3ed6], 5            72b0 cmp ax, ax
;                                          72b2 nop
;                                          72b3 nop
;                                          72b4 nop
;     72b5 jnz 0x72ba                      72b5 jnz 0x72ba
;     72b7 jmp 0x7c37   ; return           72b7 jmp 0x7c37   ; return
;
; GO.EXE is packed with LZEXE, so the offsets above are into the
; unpacked code. LZEXE left this comparison as is, at offset 0xa1b2 of
; GO.EXE. Code further on in the check also uses these bytes, but none
; of it runs anymore after the patch. Phew!

        org     100h

        mov     ax, 3d01h               ; open for writing
        mov     dx, fname
        int     21h
        mov     bx, ax                  ; file handle
        mov     ax, 4200h               ; seek from the start
        xor     cx, cx
        mov     dx, 0a1b2h
        int     21h
        mov     ah, 40h                 ; write
        mov     cx, patchlen
        mov     dx, patch
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
        ret

fname:  db      "GO.EXE", 0
patch:  cmp     ax, ax
        nop
        nop
        nop
patchlen equ    $ - patch
