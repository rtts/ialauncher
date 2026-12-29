        cpu     386
        org     100h

MISSIONS        equ     12
AUTOPILOT_DELAY equ     60
THRUST_TIME     equ     100
EF_SIZE         equ     1675537
IMAGE           equ     54a1h

INIT_ARCADE     equ     4df8h
ACCEPT          equ     471ch
AUTOPILOT_KEY   equ     18ac8h
FLIGHT_KEYS     equ     19f74h
DEBUG_COMMANDS  equ     27f4ch
DEBUG_SIZE      equ     108h
OPEN_SCREEN     equ     0aa9f4h
MENU_EVENTS     equ     0ef598h

CALL_FLIGHT     equ     1c928h
JUMP_ARCADE     equ     832d4h
CALL_MENU       equ     0aa8f2h

MISSION         equ     1201f2h
ARCADE          equ     17d28ch
AUTOPILOT       equ     1a12f5h
KEYPAD_PLUS     equ     41d49eh

%define game(address)   hooks + (address) - DEBUG_COMMANDS
%define moved(label)    DEBUG_COMMANDS + (label) - hooks

%macro  patch 3
        dd      IMAGE + %1
        dw      5
        db      %2
        dd      moved(%3) - (%1 + 5)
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
        call    pick_mission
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

pick_mission:
        xor     ah, ah
        int     1ah
        mov     ax, dx
        xor     dx, dx
        mov     bx, MISSIONS
        div     bx
        inc     dx
        mov     [mission], dx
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
        cmp     esi, EF_SIZE
        jne     .done
        sub     eax, ebp
        mov     si, patches
.patch: mov     edx, [si]
        sub     edx, eax
        mov     cx, [si + 4]
        add     si, 6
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

patches:
        patch   JUMP_ARCADE, 0e9h, arcade
        patch   CALL_MENU, 0e8h, menu
        patch   CALL_FLIGHT, 0e8h, flight
        dd      IMAGE + DEBUG_COMMANDS
        dw      hooks.end - hooks

        bits    32

hooks:
arcade: call    game(INIT_ARCADE)
        push    eax
        mov     ax, [moved(mission)]
        mov     [MISSION], ax
        mov     byte [moved(ready)], 1
        pop     eax
        ret

menu:   call    game(MENU_EVENTS)
        pushad
        cmp     byte [moved(opened)], 0
        jne     .accept
        mov     byte [moved(opened)], 1
        mov     eax, ARCADE
        call    game(OPEN_SCREEN)
        jmp     .done
.accept:
        cmp     byte [moved(ready)], 1
        jne     .done
        mov     byte [moved(ready)], 2
        call    game(ACCEPT)
.done:  popad
        ret

flight: cmp     byte [moved(engaged)], 0
        jne     .thrust
        dec     byte [moved(delay)]
        jnz     .done
        mov     byte [moved(delay)], AUTOPILOT_DELAY
        cmp     byte [AUTOPILOT], 0
        jne     .engaged
        pushad
        call    game(AUTOPILOT_KEY)
        popad
        cmp     byte [AUTOPILOT], 0
        je      .done
.engaged:
        mov     byte [moved(engaged)], 1
.thrust:
        cmp     byte [moved(thrust)], 0
        je      .done
        dec     byte [moved(thrust)]
        setnz   [KEYPAD_PLUS]
.done:  jmp     game(FLIGHT_KEYS)

mission:
        dw      1
opened: db      0
ready:  db      0
delay:  db      AUTOPILOT_DELAY
engaged:
        db      0
thrust: db      THRUST_TIME
hooks.end:
        times -(($ - hooks) > DEBUG_SIZE) db 0
patches.end:

        bits    16

hooked: db      0
exe:    db      "EF2000.EXE", 0
tail:   db      0, 13
old:    dd      0
block:  dw      0
        dw      tail, 0
        dw      5ch, 0
        dw      6ch, 0
        times 512 db 0
stack_top:
end:
