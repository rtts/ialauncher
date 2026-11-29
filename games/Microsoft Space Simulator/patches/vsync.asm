; Fix flickering at high frame rates.
;
; The SVGA driver flips pages with VESA function 0x4f07 and bx=0,
; which sets the display start without waiting. The new start only
; takes effect at the next vertical retrace, but the game immediately
; clears the page that is still on screen to draw the next frame, so a
; fast CPU shows black bands, which is actually acknowledged in the
; README. The fix is to set bx=0x80, so the BIOS waits for the retrace
; before returning:
;
;     original                             patched
;
;     18b6 mov ax, 0x4f07                  18b6 mov ax, 0x4f07
;     18b9 test bl, 0xff                   18b9 test bl, bl
;     18bc jz 0x18c9                       18bb mov bx, 0x80
;     18c0 mov cx, 0x120                   18be jz 0x18c8
;     18c3 mov dx, 0x28f                   18c0 mov cx, 0x120
;     18c6 jmp short 0x18cd                18c3 mov dx, 0x28f
;     18c8 nop                             18c6 jmp short 0x18cc
;     18c9 xor cx, cx                      18c8 xor cx, cx
;     18cb xor dx, dx                      18ca xor dx, dx
;     18cd xor bx, bx                      18cc int 0x10
;     18cf int 0x10                        18ce nop (3x)
;
; The offsets are into SVGA8.DRV, which is thankfully not compressed.

        org     100h

        mov     ax, 3d01h               ; open for writing
        mov     dx, fname
        int     21h
        mov     bx, ax                  ; file handle
        mov     ax, 4200h               ; seek from the start
        xor     cx, cx
        mov     dx, 18b9h
        int     21h
        mov     ah, 40h                 ; write
        mov     cx, patch_end - patch
        mov     dx, patch
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
        ret

fname:  db      "SVGA8.DRV", 0
patch:  db      84h, 0dbh, 0bbh, 80h, 00h, 74h, 08h, 0b9h, 20h, 01h, 0bah, 8fh
        db      02h, 0ebh, 04h, 31h, 0c9h, 31h, 0d2h, 0cdh, 10h, 90h, 90h, 90h
patch_end:
