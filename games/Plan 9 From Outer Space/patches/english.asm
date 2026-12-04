; Choose English in Plan 9 From Outer Space.
;
; The game starts by asking which language you speak, and opens
; PLAN9.BIN, FPLAN9.BIN or GPLAN9.BIN depending on the answer. The
; question is not in a script but in PLAN9.EXE itself:
;
;     original                             patched
;
;     311e  push cs                        311e  xor  ax, ax
;     311f  call 5f47h  ; show the face    3120  nop
;     3122  nop                            ...
;     3123  push cs                        ...
;     3124  call 6006h  ; ask, ax = answer ...
;     3127  nop                            3127  nop
;     3128  mov  [90h], ax                 3128  mov  [90h], ax
;
; Answer 0, English, without asking. The code starts at file offset
; 1c00h.

        org     100h

offset  equ     1c00h + 311eh

        mov     ax, 3d02h               ; open for reading and writing
        mov     dx, exe
        int     21h
        jc      done
        mov     bx, ax
        mov     ax, 4200h               ; move to the question
        mov     cx, offset >> 16
        mov     dx, offset & 0ffffh
        int     21h
        mov     ah, 40h                 ; answer English
        mov     cx, code.end - code
        mov     dx, code
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

exe:    db      "PLAN9.EXE", 0
code:   xor     ax, ax
        times   10 - ($ - code) nop
.end:
