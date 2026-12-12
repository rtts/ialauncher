; Switch title screen to scenario picker
;
; The same as tokyo.asm in Sim City Classic. 7 is Boston, the one with
; the nuclear meltdown.
;
; The game's code is compressed in SIMCITY.EXE, so it can't be patched
; in the file. But someone already cracked this copy by appending a
; loader to it, which hooks int 21h. The first time the game asks for
; the DOS version, the game has unpacked itself, and the loader
; searches it for the copy protection and patches it. The resident
; part of the loader has room to spare, so this patch makes it change
; one more jump while it's at it, in the game's main function:
;
;     original                          patched
;
;     02a4 cmp  byte [bp-0bd2h], 0 ; /A? 02a4 cmp  byte [bp-0bd2h], 0
;     02a9 jnz  02d6h  ; new city       02a9 jnz  031ah  ; scenario
;     ...                               ...
;     031a call 14beh:0a21h ; scenario  031a call 14beh:0a21h
;
; The loader is at 1ec00h in the file. It hooks in where it's done:
;
;     0129 cli                          0129 jmp  0068h
;     012a add  sp, 8
;     012d xor  ax, ax                  012d xor  ax, ax
;
; and 0068h, which held nothing, now does the same plus the jump. The
; game loads its main function at the start of the program, the
; segment the loader keeps at [93h].

        org     100h

loader  equ     1ec00h                  ; offset of the loader in the file

        mov     ax, 3d01h               ; open for writing
        mov     dx, exe
        int     21h
        jc      done
        mov     bx, ax
        mov     si, changes
next:   mov     ax, 4200h               ; move to the next change
        mov     cx, loader >> 16
        mov     dx, [si]
        int     21h
        mov     ah, 40h                 ; make it
        mov     cx, [si + 2]
        mov     dx, [si + 4]
        int     21h
        add     si, 6
        cmp     si, changes_end
        jb      next
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

exe:    db      "SIMCITY.EXE", 0

changes:
        dw      (loader & 0ffffh) + 68h, extra.end - extra, section.extra.start
        dw      (loader & 0ffffh) + 129h, hook.end - hook, section.hook.start
changes_end:

        section extra follows=.text vstart=68h

extra:  cli
        add     sp, 8
        mov     es, [93h]               ; where the game is
        cmp     word [es:2a9h], 2b75h   ; jnz 02d6h?
        jne     .done
        mov     byte [es:2aah], 31ah - 2abh ; jnz 031ah
.done:  jmp     12dh
.end:

        section hook follows=extra vstart=129h

hook:   jmp     near 68h
.end:
