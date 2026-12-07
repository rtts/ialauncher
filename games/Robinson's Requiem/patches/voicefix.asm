; Fix clipping voices
;
; START.EXE plays the voices in the films at volume 95, where 64 is
; normal. Its mixer stores each sample in a single byte, but loud
; samples don't fit and flip from positive to negative, which sounds
; terrible, so set the volume of the voices to 48.
;
; START.EXE is on the CD, so change the CD image before it's mounted.
;
;     original                          patched
;
;     151fe mov byte [edi+3], 5fh       151fe mov byte [edi+3], 30h

        org     100h

        mov     ax, 3d01h               ; open for writing
        mov     dx, image
        int     21h
        jc      done
        mov     bx, ax                  ; file handle
        mov     ax, 4200h               ; move to the volume
        mov     cx, 1682h
        mov     dx, 6fd1h
        int     21h
        mov     ah, 40h                 ; write the new volume
        mov     cx, 1
        mov     dx, volume
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

image:  db      "CD\ROBIN.BIN", 0
volume: db      30h
