        org     100h

WAIT_OFFSET     equ     1ac7ch
NORMAL_WAIT     equ     5600
SHORT_WAIT      equ     5 * 70

        mov     sp, stack_top
        mov     bx, (end - $$ + 100h + 15) / 16
        mov     ah, 4ah
        int     21h
        mov     [block + 4], cs
        mov     [block + 8], cs
        mov     [block + 12], cs
        cmp     byte [80h], 2
        jb      .run
        cmp     byte [82h], '1'
        jne     .run
        mov     ax, 3521h
        int     21h
        mov     [old], bx
        mov     [old + 2], es
        mov     dx, hook
        mov     ax, 2521h
        int     21h
.run:   push    cs
        pop     es
        mov     dx, exe
        mov     bx, block
        mov     ax, 4b00h
        int     21h
        cli
        mov     ax, cs
        mov     ss, ax
        mov     sp, stack_top
        sti
        lds     dx, [cs:old]
        mov     ax, ds
        test    ax, ax
        jz      .exit
        mov     ax, 2521h
        int     21h
.exit:  mov     ah, 4dh
        int     21h
        mov     ah, 4ch
        int     21h

hook:   cmp     ah, 3fh
        je      .read
        jmp     far [cs:old]
.read:  sti
        push    ax
        push    cx
        push    dx
        mov     ax, 4201h
        xor     cx, cx
        xor     dx, dx
        pushf
        call    far [cs:old]
        mov     [cs:position], ax
        mov     [cs:position + 2], dx
        pop     dx
        pop     cx
        pop     ax
        pushf
        call    far [cs:old]
        pushf
        jc      .done
        push    eax
        push    ebx
        movzx   eax, ax
        mov     ebx, WAIT_OFFSET
        sub     ebx, [cs:position]
        jb      .skip
        inc     ebx
        cmp     ebx, eax
        jae     .skip
        dec     bx
        add     bx, dx
        cmp     word [bx], NORMAL_WAIT
        jne     .skip
        mov     word [bx], SHORT_WAIT
.skip:  pop     ebx
        pop     eax
.done:  popf
        retf    2

exe:    db      "MRBOOM30.EXE", 0
tail:   db      0, 13
old:    dd      0
position:
        dd      0
block:  dw      0
        dw      tail, 0
        dw      5ch, 0
        dw      6ch, 0
        times 256 db 0
stack_top:
end:
