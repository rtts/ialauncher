        org     100h

VERSION         equ     0ch
SHOW_FLAGS      equ     0cc2ah
LANGUAGE        equ     0f0a8h
DEMO_BUTTON     equ     10b4h
ENGLISH         equ     1
CALL_FAR        equ     1effh
RETF_NOP        equ     90cbh

        cld
        mov     sp, stack_top
        mov     bx, (end - $$ + 100h + 15) / 16
        mov     ah, 4ah
        int     21h
        cmp     byte [80h], 2
        jb      run
        cmp     byte [82h], '1'
        jne     run
        mov     ax, 3521h
        int     21h
        mov     [old], bx
        mov     [old + 2], es
        mov     ax, 2521h
        mov     dx, int21
        int     21h
        mov     byte [hooked], 1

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
        cmp     byte [cs:hooked], 0
        je      .exit
        lds     dx, [cs:old]
        mov     ax, 2521h
        int     21h
.exit:  mov     ah, 4dh
        int     21h
        mov     ah, 4ch
        int     21h

int21:  cmp     ah, 30h
        jne     .old
        push    bp
        mov     bp, sp
        cmp     word [bp + 2], VERSION
        jne     .done
        push    ax
        push    cx
        push    si
        push    di
        push    ds
        push    es
        mov     es, [bp + 4]
        push    cs
        pop     ds
        cld
        mov     si, patches
        mov     cx, (patches.end - patches) / 4
.patch: lodsw
        mov     di, ax
        movsw
        loop    .patch
        pop     es
        pop     ds
        pop     di
        pop     si
        pop     cx
        pop     ax
.done:  pop     bp
.old:   jmp     far [cs:old]

patches:
        dw      SHOW_FLAGS, CALL_FAR
        dw      SHOW_FLAGS + 2, DEMO_BUTTON
        dw      SHOW_FLAGS + 4, RETF_NOP
        dw      LANGUAGE, ENGLISH
        dw      LANGUAGE + 2, ENGLISH
.end:

hooked: db      0
exe:    db      "GO.COM", 0
tail:   db      0, 13
old:    dd      0
block:  dw      0
        dw      tail, 0
        dw      5ch, 0
        dw      6ch, 0
        times 512 db 0
stack_top:
end:
