        cpu     386
        org     100h

TITLE_SECONDS   equ     30
TEAMS           equ     28
COMPUTER        equ     5
START           equ     2
UR_SIZE         equ     749337
OBJECT          equ     2a000h - 10000h

GET_KEY         equ     34e2fh
TITLE_KEY       equ     1064fh
EXIT            equ     1026ah
STOP_KEYBOARD   equ     34883h
STOP_SOUND      equ     5edb6h
MENU            equ     3e54bh
MAIN_MENU       equ     42968h
SETUP           equ     42e5fh
SETUP_CHOICE    equ     42e8dh
HIDE_MOUSE      equ     31208h
CHDIR           equ     5513bh
ALLOCATE        equ     2f6c9h
FREE            equ     2f96bh
READ_TEAM       equ     64b9ah
UNPACK_TEAM     equ     64c67h
SWAP_TEAMS      equ     43a84h
RESET_PLAYERS   equ     42aaeh

GAME_DIR        equ     0a34beh
MENU_ITEM       equ     0b8300h
CONTROLS        equ     0c1e42h
CONTROLS_2      equ     0c1e52h
BUTTON          equ     0c61e8h
HOME_PICKED     equ     0cdda0h
VISITOR_PICKED  equ     0cdda4h
TEAM_BUFFER     equ     0ce2ach

%macro  patch 3
        dd      OBJECT + %1
        db      %3
        db      0b8h
%%hook: dd      %2
        db      0ffh, 0d0h
        times %3 - 7 db 90h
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
        call    pick_teams
        call    link_hooks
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

pick_teams:
        xor     ah, ah
        int     1ah
        mov     ax, dx
        xor     dx, dx
        mov     bx, TEAMS
        div     bx
        mov     cx, dx
        xor     dx, dx
        mov     bx, TEAMS - 1
        div     bx
        mov     ax, dx
        add     ax, cx
        inc     ax
        mov     bl, TEAMS
        div     bl
        mov     al, ah
        mov     di, visitor + 5
        call    .write
        mov     al, cl
        mov     di, home + 5
.write: aam
        xchg    al, ah
        add     ax, '00'
        mov     [di], ax
        ret

link_hooks:
        xor     eax, eax
        mov     ax, cs
        shl     eax, 4
        add     [patches.title + 6], eax
        add     [patches.menu + 6], eax
        add     [patches.setup + 6], eax
        add     [patches.exit + 6], eax
        ret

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
        cmp     esi, UR_SIZE
        jne     .done
        sub     eax, ebp
        mov     si, patches
.patch: mov     edx, [si]
        sub     edx, eax
        movzx   cx, byte [si + 4]
        add     si, 5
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
        cmp     si, patches.end
        jb      .patch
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

title_key:
        mov     eax, [esp]
        add     eax, GET_KEY - (TITLE_KEY + 7)
        call    eax
        test    eax, eax
        jnz     .done
        mov     eax, [esp]
        mov     eax, [eax - (TITLE_KEY + 7) + 1063ch]
        mov     eax, [eax]
        cmp     byte [eax], 59 - TITLE_SECONDS
        ja      .none
        mov     al, 1
        test    al, al
        ret
.none:  xor     eax, eax
.done:  ret

main_menu:
        push    ebx
        push    esi
        call    .here
.here:  pop     esi
        mov     ebx, [esp + 16]
        sub     ebx, MENU_ITEM
        cmp     byte [esi + started - .here], 0
        jne     .menu
        mov     byte [esi + started - .here], 1
        xor     eax, eax
        mov     [ebx + MENU_ITEM], eax
        jmp     .done
.menu:  call    restore
        mov     eax, [esp + 8]
        add     eax, MENU - (MAIN_MENU + 7)
        push    dword [esp + 24]
        push    dword [esp + 24]
        push    dword [esp + 24]
        push    dword [esp + 24]
        call    eax
        add     esp, 16
.done:  pop     esi
        pop     ebx
        ret     16

setup:  mov     eax, [esp]
        push    ebx
        push    esi
        push    edi
        call    .here
.here:  pop     esi
        lea     edi, [eax - (SETUP + 7)]
        mov     ebx, [eax]
        sub     ebx, BUTTON
        cmp     byte [esi + picked - .here], 0
        je      .pick
        lea     eax, [edi + HIDE_MOUSE]
        call    eax
        mov     eax, [ebx + BUTTON]
        lea     edx, [edi + SETUP + 11]
        pop     edi
        pop     esi
        pop     ebx
        mov     [esp], eax
        jmp     edx

.pick:  mov     byte [esi + picked - .here], 1
        lea     eax, [ebx + GAME_DIR]
        push    eax
        lea     eax, [edi + CHDIR]
        call    eax
        push    byte 0
        push    dword 60000h
        lea     eax, [edi + ALLOCATE]
        call    eax
        add     esp, 12
        mov     [ebx + TEAM_BUFFER], eax
        lea     eax, [esi + visitor - .here]
        call    .load
        lea     eax, [edi + SWAP_TEAMS]
        call    eax
        lea     eax, [esi + home - .here]
        call    .load
        lea     eax, [ebx + TEAM_BUFFER]
        push    eax
        lea     eax, [edi + FREE]
        call    eax
        pop     eax
        mov     dword [ebx + HOME_PICKED], 1
        mov     dword [ebx + VISITOR_PICKED], 1
        mov     ax, [ebx + CONTROLS]
        mov     [esi + controls - .here], ax
        mov     ax, [ebx + CONTROLS_2]
        mov     [esi + controls_2 - .here], ax
        mov     word [ebx + CONTROLS], COMPUTER
        mov     word [ebx + CONTROLS_2], COMPUTER
        mov     byte [esi + changed - .here], 1
        mov     dword [ebp - 20h], START
        lea     eax, [edi + SETUP_CHOICE]
        pop     edi
        pop     esi
        pop     ebx
        mov     [esp], eax
        ret

.load:  push    eax
        lea     eax, [edi + READ_TEAM]
        call    eax
        pop     eax
        lea     eax, [edi + UNPACK_TEAM]
        call    eax
        lea     eax, [edi + RESET_PLAYERS]
        jmp     eax

exit:   push    ebx
        mov     eax, [esp + 4]
        mov     ebx, [eax - (EXIT + 7) + 10277h]
        sub     ebx, CONTROLS
        call    restore
        mov     eax, [esp + 4]
        add     eax, STOP_KEYBOARD - (EXIT + 7)
        call    eax
        mov     eax, [esp + 4]
        add     eax, STOP_SOUND - (EXIT + 7)
        call    eax
        pop     ebx
        ret

restore:
        push    esi
        call    .here
.here:  pop     esi
        cmp     byte [esi + changed - .here], 0
        je      .done
        mov     byte [esi + changed - .here], 0
        mov     ax, [esi + controls - .here]
        mov     [ebx + CONTROLS], ax
        mov     ax, [esi + controls_2 - .here]
        mov     [ebx + CONTROLS_2], ax
.done:  pop     esi
        ret

        bits    16

patches:
.title: patch   TITLE_KEY, title_key, 7
.menu:  patch   MAIN_MENU, main_menu, 8
.setup: patch   SETUP, setup, 7
.exit:  patch   EXIT, exit, 10
.end:

home:   db      "TEAM300.TM"
        times 60h - ($ - home) db 0
visitor:
        db      "TEAM301.TM"
        times 60h - ($ - visitor) db 0
started:
        db      0
picked: db      0
changed:
        db      0
controls:
        dw      0
controls_2:
        dw      0
hooked: db      0
exe:    db      "UR.EXE", 0
tail:   db      0, 13
old:    dd      0
block:  dw      0
        dw      tail, 0
        dw      5ch, 0
        dw      6ch, 0
        times 512 db 0
stack_top:
end:
