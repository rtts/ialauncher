        org     100h

UNPACKER        equ     2b2fh
UNPACKED        equ     0feh
ENTRY           equ     0c4b4h

RANDOM          equ     3bh
TITLE           equ     253h
TITLE_SCREEN    equ     2bdh
START_MATCH     equ     46fh
JUMP_BALL       equ     943h
TOSS            equ     94dh
RESET           equ     3e5dh
LINEUP_DONE     equ     796fh
LINEUP_LOOP     equ     795ah
LINEUP_NEXT     equ     79eah
SEED            equ     96a4h

STATE           equ     6ah
MINUTES         equ     6ch
CONTROLS        equ     6eh
PERIOD          equ     90h
WAITING         equ     0f0h
TICKS           equ     104h
FIRST_LINEUP    equ     20ch
LEFT_PLAYER     equ     0aca9h
RIGHT_PLAYER    equ     0acaah
LENGTH          equ     0acadh
LEFT_TEAM       equ     0aea6h
RIGHT_TEAM      equ     0aea8h

        cld
        mov     sp, stack_top
        mov     bx, (end - $$ + 100h + 15) / 16
        mov     ah, 4ah
        int     21h
        mov     [block + 4], cs
        mov     [block + 8], cs
        mov     [block + 12], cs
        mov     ax, 4b01h
        mov     dx, exe
        mov     bx, block
        int     21h
        jc      exit
        mov     ah, 62h
        int     21h
        mov     es, bx
        mov     word [es:0ah], finished
        mov     [es:0ch], cs
        cmp     byte [80h], 2
        jb      .run
        cmp     byte [82h], '1'
        jne     .run
        push    bx
        add     bx, 10h + UNPACKER
        mov     es, bx
        pop     bx
        cmp     word [es:UNPACKED], 0ff2eh
        jne     .run
        cmp     byte [es:UNPACKED + 2], 2fh
        jne     .run
        mov     word [es:UNPACKED], 60cdh
        mov     ax, 2560h
        mov     dx, unpacked
        int     21h
.run:   mov     ds, bx
        mov     es, bx
        cli
        mov     ss, [cs:block + 16]
        mov     sp, [cs:block + 14]
        sti
        jmp     far [cs:block + 18]

finished:
        mov     ax, cs
        mov     ds, ax
        cli
        mov     ss, ax
        mov     sp, stack_top
        sti
exit:   mov     ah, 4ch
        int     21h

unpacked:
        add     sp, 6
        sti
        cld
        push    ds
        mov     bx, ds
        add     bx, 10h
        mov     es, bx
        mov     ax, cs
        mov     ds, ax
        mov     si, patches
.next:  lodsw
        test    ax, ax
        jz      .start
        xchg    ax, di
        lodsw
        xchg    ax, cx
        rep     movsb
        jmp     .next
.start: pop     ds
        push    ds
        pop     es
        push    bx
        mov     ax, ENTRY
        push    ax
        retf

patches:
        dw      TITLE, 3
        db      0e9h
        dw      TITLE_SCREEN - TITLE - 3
        dw      LINEUP_NEXT, 3
        db      0e9h
        dw      TITLE_SCREEN + lineup - code - LINEUP_NEXT - 3
        dw      JUMP_BALL, 8
        mov     word [WAITING], 0
        db      0ebh, TOSS - JUMP_BALL - 8
        dw      TITLE_SCREEN, code_end - code

%define game(address) (code + (address) - TITLE_SCREEN)

code:   xor     ah, ah
        int     1ah
        xchg    ax, dx
        push    cs
        call    game(SEED)
        call    match
        jmp     game(START_MATCH)

match:  mov     ax, 10
        push    ax
        push    cs
        call    game(RANDOM)
        mov     [LEFT_TEAM], ax
        mov     ax, 9
        push    ax
        push    cs
        call    game(RANDOM)
        add     sp, 4
        cmp     ax, [LEFT_TEAM]
        jb      .teams
        inc     ax
.teams: mov     [RIGHT_TEAM], ax
        xor     ax, ax
        mov     [LEFT_PLAYER], al
        mov     [RIGHT_PLAYER], al
        mov     word [CONTROLS], 4
        mov     byte [LENGTH], 3
        mov     word [MINUTES], 12
        ret

lineup: mov     ax, 1dh
        cmp     word [FIRST_LINEUP], 0
        jne     .done
        cmp     word [TICKS], 48
        jl      .wait
        mov     al, 31h
        cmp     word [PERIOD], 5
        jl      .done
        push    cs
        call    game(RESET)
        call    match
        mov     al, 8
.done:  mov     [STATE], ax
        jmp     game(LINEUP_DONE)
.wait:  jmp     game(LINEUP_LOOP)
code_end:

        dw      0

exe:    db      "BBALL.EXE", 0
tail:   db      0, 13
block:  dw      0
        dw      tail, 0
        dw      5ch, 0
        dw      6ch, 0
        dd      0
        dd      0
        times 256 db 0
stack_top:
end:
