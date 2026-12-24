        org     100h

DELAY           equ     55
FIRST_DELAY     equ     182
FIRST           equ     118fh
FROM_MENU       equ     117eh - 0e1h
FROM_MOVIE      equ     117eh - 6e9h
MENU            equ     0b57h
POLL            equ     389h
CHECK           equ     340h
CHECK_2         equ     2fe0h
WINDOW          equ     19ebh
WINDOW_STATE    equ     -18h
WINDOW_PAUSES   equ     10101110b
OR_AX_AX        equ     0c00bh
JZ_SHORT        equ     74h
JNZ_OVER_JMP    equ     0375h
JMP_NEAR        equ     0e9h

        cld
        mov     sp, stack_top
        mov     bx, (end - $$ + 100h + 15) / 16
        mov     ah, 4ah
        int     21h
        mov     ax, 3521h
        int     21h
        mov     [old], bx
        mov     [old + 2], es
        cmp     byte [80h], 2
        jb      run
        cmp     byte [82h], '1'
        jne     run
        mov     ax, 2521h
        mov     dx, int21
        int     21h

run:    mov     ax, cs
        mov     es, ax
        mov     [block + 4], ax
        mov     [block + 8], ax
        mov     [block + 12], ax
        mov     ax, 4b00h
        mov     dx, exe
        mov     bx, block
        int     21h
        mov     ax, cs
        cli
        mov     ss, ax
        mov     sp, stack_top
        sti
        lds     dx, [cs:old]
        mov     ax, 2521h
        int     21h
        mov     ah, 4dh
        int     21h
        mov     ah, 4ch
        int     21h

int21:  cmp     ah, 0bh
        je      has_key
        cmp     ah, 7
        jne     .old
        cmp     byte [cs:key], 0
        je      .old
        mov     al, [cs:key]
        mov     byte [cs:key], 0
        iret
.old:   jmp     far [cs:old]

has_key:
        push    bp
        mov     bp, sp
        push    ax
        push    bx
        push    cx
        push    dx
        push    si
        push    di
        push    ds
        push    es
        push    cs
        pop     ds
        call    find_pause
        xor     bx, bx
        mov     es, bx
        mov     bx, [es:46ch]
        cmp     ax, [pause]
        je      .same
        mov     [pause], ax
        mov     [since], bx
.same:  test    ax, ax
        jz      .no
        sub     bx, [since]
        mov     cx, DELAY
        cmp     ax, FIRST
        jne     .wait
        mov     cx, FIRST_DELAY
.wait:  cmp     bx, cx
        jb      .no
        mov     [key], dl
        mov     word [pause], 0
        cmp     dl, 'i'
        jne     .yes
        inc     byte [chosen]
.yes:   stc
        jmp     .pop
.no:    clc
.pop:   pop     es
        pop     ds
        pop     di
        pop     si
        pop     dx
        pop     cx
        pop     bx
        pop     ax
        pop     bp
        jnc     int21.old
        mov     al, 0ffh
        iret

find_pause:
        mov     ax, [bp + 4]
        sub     ax, [bp + 10]
        cmp     ax, FROM_MOVIE
        je      .movie
        cmp     ax, FROM_MENU
        jne     .none
        cmp     word [bp + 8], MENU
        jne     .none
        cmp     byte [chosen], 0
        jne     .none
        mov     ax, MENU
        mov     dl, 'i'
        ret

.movie: cmp     word [bp + 8], POLL
        jne     .none
        cmp     word [bp + 16], CHECK
        jne     .none
        lea     si, [bp + 22]
        cmp     word [ss:si], CHECK_2
        jne     .caller
        add     si, 6
.caller:
        les     di, [ss:si]
        cmp     word [es:di], OR_AX_AX
        jne     .none
        cmp     di, WINDOW
        je      .window
        mov     al, [es:di + 3]
        cmp     byte [es:di + 2], JZ_SHORT
        je      .loop
        cmp     word [es:di + 2], JNZ_OVER_JMP
        jne     .none
        cmp     byte [es:di + 4], JMP_NEAR
        jne     .none
        mov     al, [es:di + 6]
.loop:  test    al, al
        jns     .none
        mov     ax, di
        mov     dl, ' '
        ret

.window:
        mov     bx, [bp + 14]
        mov     cx, [ss:bx + WINDOW_STATE]
        cmp     cx, 7
        ja      .none
        mov     al, WINDOW_PAUSES
        shr     al, cl
        test    al, 1
        jz      .none
        mov     ax, di
        add     ax, cx
        mov     dl, ' '
        ret

.none:  xor     ax, ax
        ret

exe:    db      "ULTIMA6.EXE", 0
tail:   db      0, 13
key:    db      0
chosen: db      0
pause:  dw      0
since:  dw      0
old:    dd      0
block:  dw      0
        dw      tail, 0
        dw      5ch, 0
        dw      6ch, 0
        times 256 db 0
stack_top:
end:
