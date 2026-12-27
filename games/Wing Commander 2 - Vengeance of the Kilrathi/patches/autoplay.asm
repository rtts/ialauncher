        cpu     386
        org     100h

WC2_SIZE        equ     363696
PATCH           equ     52e6bh
OR_DI_DI        equ     0ff0bh
INT_60H         equ     60cdh
TITLE_MENU      equ     4a2h
START_NEW_GAME  equ     1
CLOCK           equ     0d130h
DELAY           equ     3 * 60

        cld
        mov     sp, stack_top
        mov     bx, (end - $$ + 100h + 15) / 16
        mov     ah, 4ah
        int     21h
        cmp     byte [80h], 2
        jb      run
        cmp     byte [82h], '1'
        jne     run
        mov     ax, 3560h
        int     21h
        mov     [old60], bx
        mov     [old60 + 2], es
        mov     ax, 2560h
        mov     dx, int60
        int     21h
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
        lds     dx, [cs:old60]
        mov     ax, 2560h
        int     21h
.exit:  mov     ah, 4dh
        int     21h
        mov     ah, 4ch
        int     21h

int60:  push    ax
        test    di, di
        jnz     .done
        cmp     byte [cs:clicked], 0
        jne     .done
        cmp     word [bp + 2], TITLE_MENU
        jne     .done
        mov     ax, [CLOCK]
        cmp     byte [cs:waiting], 0
        jne     .wait
        mov     byte [cs:waiting], 1
        mov     [cs:since], ax
.wait:  sub     ax, [cs:since]
        cmp     ax, DELAY
        jb      .done
        mov     di, START_NEW_GAME
.done:  test    di, di
        jz      .exit
        cmp     word [bp + 2], TITLE_MENU
        jne     .exit
        mov     byte [cs:clicked], 1
.exit:  pop     ax
        sti
        test    di, di
        retf    2

int21:  cmp     ah, 3fh
        je      .read
        jmp     far [cs:old]
.read:  pushf
        call    far [cs:old]
        jc      .done
        call    apply
        clc
.done:  sti
        retf    2

apply:  pushad
        push    ds
        push    es
        push    ds
        pop     es
        push    cs
        pop     ds
        mov     di, dx
        movzx   ebp, ax
        cmp     bp, 2
        jb      .done
        cmp     bx, 5
        jb      .done
        mov     al, 1
        call    seek
        jc      .done
        push    eax
        mov     al, 2
        call    seek
        mov     esi, eax
        pop     eax
        push    eax
        mov     dx, ax
        shr     eax, 16
        mov     cx, ax
        mov     ax, 4200h
        pushf
        call    far [old]
        pop     eax
        cmp     esi, WC2_SIZE
        jne     .done
        mov     edx, PATCH
        sub     edx, eax
        add     edx, ebp
        dec     ebp
        cmp     edx, ebp
        jae     .done
        add     di, dx
        cmp     word [es:di], OR_DI_DI
        jne     .done
        mov     word [es:di], INT_60H
.done:  pop     es
        pop     ds
        popad
        ret

seek:   mov     ah, 42h
        xor     cx, cx
        xor     dx, dx
        pushf
        call    far [old]
        push    dx
        push    ax
        pop     eax
        ret

hooked: db      0
waiting:
        db      0
clicked:
        db      0
since:  dw      0
exe:    db      "WC2.EXE", 0
tail:   db      0, 13
old:    dd      0
old60:  dd      0
block:  dw      0
        dw      tail, 0
        dw      5ch, 0
        dw      6ch, 0
        times 512 db 0
stack_top:
end:
