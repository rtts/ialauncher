; Make keyboard work again in Omnicron Conspiracy.
;
; SCODE.EXE installs its own int 9 and int 16h handlers, which keep
; keys in a buffer of their own instead of the BIOS keyboard buffer.
; It then runs PLAY.EXE, which plays the title music until int 21h
; function 0bh reports that Enter was pressed. Real DOS answers that
; call through int 16h, but DOSBox looks at the BIOS keyboard buffer
; directly, which stays empty, so the title screen never ends. The
; patch makes PLAY.EXE's kbhit() ask int 16h itself:
;
;     original                             patched
;
;     212a push bp                         212a mov ah, 1
;     212b mov bp, sp                      212c int 16h
;     212d mov ah, 0bh                     212e mov ax, 0
;     212f int 21h                         2131 jz 0x2134
;     2131 xor ah, ah                      2133 dec ax
;     2133 mov sp, bp                      2134 ret
;     2135 pop bp
;     2136 ret
;
; The code starts after PLAY.EXE's 0x200-byte header, so 0x212a is at
; offset 0x232a of the file.

        org     100h

        mov     ax, 3d01h               ; open for writing
        mov     dx, fname
        int     21h
        mov     bx, ax                  ; file handle
        mov     ax, 4200h               ; seek from the start
        xor     cx, cx
        mov     dx, 232ah
        int     21h
        mov     ah, 40h                 ; write
        mov     cx, patchlen
        mov     dx, patch
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
        ret

fname:  db      "PLAY.EXE", 0
patch:  mov     ah, 1
        int     16h
        mov     ax, 0
        jz      .done
        dec     ax
.done:  ret
patchlen equ    $ - patch
