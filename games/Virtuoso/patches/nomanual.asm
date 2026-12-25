; Bypass Virtuoso's copy protection
;
; The function that asks for a word from the manual returns 1 when the
; answer is right. This patch makes it return 1 without asking.
;
;     file offset   original                patched
;
;     0x33d2f       push    80h             mov     eax, 1
;     0x33d34       call    <stack check>   ret

        org     100h

        mov     ax, 3d02h               ; open, read and write
        mov     dx, fname
        int     21h
        jc      done
        xchg    bx, ax                  ; bx = file handle
        call    seek
        mov     ah, 3fh                 ; read the current code
        mov     cx, original_end - original
        mov     dx, buffer
        int     21h
        mov     si, buffer
        mov     di, original
        repe    cmpsb
        jne     close                   ; other version, or already patched
        call    seek
        mov     ah, 40h                 ; write the patch
        mov     cx, patch_end - patch
        mov     dx, patch
        int     21h
close:  mov     ah, 3eh
        int     21h
done:   ret

seek:   mov     ax, 4200h
        mov     cx, 3
        mov     dx, 3d2fh
        int     21h
        ret

original:
        db      68h, 80h, 0, 0, 0, 0e8h, 0beh, 0bah, 0, 0
original_end:

        bits    32
patch:  mov     eax, 1
        ret
patch_end:

fname:  db      "VIRTUOSO.EXE", 0
buffer:
