; Fix 33 year old bug
;
; In 1993 Copysoft shipped Skunny: Lost in Space with a sound library
; called the WORX Toolkit. Before playing a sample, WORX makes sure
; its 8K buffer doesn't straddle a 64K boundary, which the DMA
; controller can't cross. If it does, WORX moves the buffer 4K. On
; about one setup in sixteen, the first sound effect then lands on top
; of the game, and the game locks up. Which setup depends only on
; where DOS happens to load the program.
;
; Copysoft knew about the lock-ups. From HELPME.TXT:
;
;     Q. I have the SOUND BLASTER option set but when I am playing the
;        game the program "locks"
;
;     A. Again this means that the SOUND BLASTER may have been
;        detected but the IRQ and BASE IO address settings are still
;        incorrect or there is a conflict with some hardware or
;        software.
;
; The same file has advice for running out of memory: load DOS high,
; change DEVICE= to DEVICEHIGH=, or boot from a floppy. Each of these
; moves the game to a different address, so each one either cured the
; lock-up or caused it, and the IRQ took the blame either way.
;
; A useful tip that is not present in HELPME would have been to run
; the LOADFIX command before running the game. This moves the game to
; a different address, with fifteen in sixteen odds of a better one.
;
; Copysoft did pin down one WORX bug. The interrupt handler only
; acknowledges the first of the PC's two interrupt controllers, so on
; IRQ 10 the card gets to interrupt exactly once:
;
;     PLEASE DON'T USE IRQ 10, SKUNNY DON'T LIKE IT. YOU WILL NOT HEAR
;     ALL THE SOUNDS IN THE GAME !!
;
; The actual fix is changing one byte in LOST.EXE and SPACE.EXE.

        org     100h

        cld
        mov     si, files
next:   lodsw                           ; file name
        test    ax, ax
        jz      done
        mov     dx, ax
        mov     ax, 3d01h               ; open for writing
        int     21h
        mov     bx, ax                  ; file handle
        lodsw                           ; offset of the 10h
        mov     dx, ax
        lodsw
        mov     cx, ax
        jc      next
        mov     ax, 4200h               ; move to it
        int     21h
        mov     ah, 40h                 ; write 20h
        mov     cx, 1
        mov     dx, fix
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
        jmp     next
done:   ret

files:  dw      lost
        dd      12c5ch
        dw      space
        dd      10af0h
        dw      0
lost:   db      "LOST.EXE", 0
space:  db      "SPACE.EXE", 0
fix:    db      20h
