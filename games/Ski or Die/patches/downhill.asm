; Play the downhill tune on the title screen
;
; Both tunes use the same format, but SKI2.BIN is stored as is and
; DHTUNE.LZW is compressed, so the patch also switches to the routine
; that loads and decompresses the event tunes:
;
;     original                             patched
;
;     0f4 mov si, 3d0h  ; "ski2.bin"       0f4 mov si, 38ah  ; "dhtune.lzw"
;     0f7 xor di, di                       0f7 xor di, di
;     0f9 call 5eafh    ; load             0f9 call 814dh    ; load, unpack
;     0fc shr ax, 1                        0fc jmp short 108h
;     0fe shr ax, 1                        0fe ...
;     100 shr ax, 1
;     102 shr ax, 1
;     104 inc ax
;     105 call 6298h    ; allocate
;     108 ...                              108 ...
;
; The routine at 814dh allocates its own memory, so the allocation is
; skipped. It was wrong anyway; AX holds a segment, not a size.
;
; SKIEGA is packed with EXEPACK, but these bytes happen to be stored
; uncompressed, after the 200h-byte header.

        org     100h

offset  equ     200h + 0f4h

        mov     ax, 3d01h               ; open for writing
        mov     dx, exe
        int     21h
        jc      done
        mov     bx, ax                  ; file handle
        mov     ax, 4200h               ; move to the loader
        xor     cx, cx
        mov     dx, offset
        int     21h
        mov     ah, 40h                 ; replace it
        mov     cx, patch.end - patch
        mov     dx, patch
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

exe:    db      "SKIEGA", 0
patch:  mov     si, 38ah                ; "dhtune.lzw"
        xor     di, di
        call    patch + 814dh - 0f4h
        jmp     short patch + 108h - 0f4h
.end:
