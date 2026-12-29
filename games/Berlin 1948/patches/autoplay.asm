        org     100h

VERSION         equ     0ch
SHOW_PICTURE    equ     4392h
LOAD_FONT       equ     43d8h
MENU            equ     4433h
INTRO           equ     443ch
INSTRUCTIONS    equ     1823h
FREE_PICTURE    equ     1878h
WAIT_KEY        equ     1890h
START_CLOCK     equ     1899h
SCENES          equ     0b212h
BLACK           equ     80

%macro  jump 2
        dw      %1
        db      0ebh, %2 - (%1 + 2)
%endmacro

%macro  time 2
        dw      SCENES + 4 * %1, %2 - BLACK
%endmacro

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
        jump    SHOW_PICTURE, LOAD_FONT
        jump    MENU, INTRO
        jump    INSTRUCTIONS, FREE_PICTURE
        jump    WAIT_KEY, START_CLOCK
        time    0, 80
        time    1, 127
        time    3, 139
        time    4, 149
        time    5, 205
.end:

hooked: db      0
exe:    db      "VVOR.EXE", 0
tail:   db      0, 13
old:    dd      0
block:  dw      0
        dw      tail, 0
        dw      5ch, 0
        dw      6ch, 0
        times 512 db 0
stack_top:
end:
