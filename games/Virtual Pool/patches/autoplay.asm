        cpu     386
        org     100h

POOL_SIZE       equ     325195
IMAGE           equ     716dh
MENU            equ     112bbh
MENU_SIZE       equ     17
START_DEMO      equ     112deh
GET_TIME        equ     0ed3h
LAST_INPUT      equ     2e74eh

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
        test    bp, bp
        jz      .done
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
        cmp     esi, POOL_SIZE
        jne     .done
        mov     edx, IMAGE + MENU
        sub     edx, eax
        add     edx, ebp
        mov     si, menu
        mov     cx, MENU_SIZE
.byte:  cmp     edx, ebp
        jae     .next
        mov     bl, [si]
        push    di
        add     di, dx
        mov     [es:di], bl
        pop     di
.next:  inc     edx
        inc     si
        loop    .byte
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

        bits    32

menu:   call    $ + GET_TIME - MENU
        xchg    eax, [LAST_INPUT]
        test    eax, eax
        jz      $ + START_DEMO - MENU - ($ - menu)
        times MENU_SIZE - ($ - menu) nop

        bits    16

hooked: db      0
exe:    db      "POOL.EXE", 0
tail:   db      0, 13
old:    dd      0
block:  dw      0
        dw      tail, 0
        dw      5ch, 0
        dw      6ch, 0
        times 512 db 0
stack_top:
end:
