; Play the game by itself
;
; Star Breaker has no demo mode: the title screen cycles between
; "PRESS FIRE TO START" and the credits until somebody presses fire.
; This loader adds one. It loads STARB.EXE with DOS function 4B01h
; (load but don't run), hooks the joystick routine of the game, and
; then jumps to the game's entry point. It stays in memory as the
; parent, with the autopilot that the hook calls.
;
;
; How the game reads its controls
; -------------------------------
;
; The data segment of the game is at 653h into the image, and the code
; segment at 0. Once per frame, the game calls a routine at 4186h that
; reads the keyboard, the mouse and a joystick on the parallel port,
; and combines them into one word at [173ch]:
;
;     1 = up, 2 = down, 4 = left, 8 = right, 80h = fire
;
; Every path through the routine ends at the `ret` at 42b0h, which is
; followed by the parallel port routine at 42b1h. It is called only
; from 41b6h, and since DOSBox has no joystick there, it always
; returns 0. The patch replaces that call with `xor al, al` and uses
; its space for the hook:
;
;     original                          patched
;
;     41b6 call 42b1h                   41b6 xor  al, al
;                                       41b8 nop
;     ...                               ...
;     42b0 ret                          42b0 call far hook
;     42b1 mov  dx, 378h                42b5 ret
;
;
; What the game keeps in memory
; -----------------------------
;
; The game objects are in a table at [2f76h], 24h bytes each. The
; first word is a set of flags, 0 for a free slot and negative after
; the last one. The player's ship comes first. The words that matter:
;
;     +0    flags, bit 2 is set for the aliens
;     +6    x, from 0 to 2559, where the planet wraps around
;     +8    y
;     +10h  where the ship faces, from 0 (left) to 4 (right)
;
; The shields are at [1750h], the ammo at [174ch] and the thruster
; fuel at [174eh], which run out at 3eh, 7ch and 3e0h.
;
;
; The autopilot
; -------------
;
; Every frame, the autopilot looks for the nearest alien around the
; planet, turns toward it and flies to its height. When the alien is
; close and in front of the ship, it stops pushing, so the ship
; doesn't ram it. The fire button changes every 8 calls: the title
; screen waits for fire to be released, pressed and released again,
; and the routine is called much more often there than in the game.
;
; It also tops up the shields, ammo and fuel, so the demo never ends.
; The keys still work, but the autopilot overrides the controls.

        org     100h

HOOK    equ     42b0h
JOYCALL equ     41b6h
CONTROL equ     173ch
SHIELDS equ     1750h
AMMO    equ     174ch
FUEL    equ     174eh
OBJECTS equ     2f76h
SIZE    equ     24h
WIDTH   equ     2560

        mov     sp, stack_top
        mov     bx, (end - $$ + 100h + 15) / 16
        mov     ah, 4ah                 ; shrink to what we use
        int     21h
        mov     [block + 4], cs
        mov     [block + 8], cs
        mov     [block + 12], cs
        mov     ax, 4b01h               ; load the game
        mov     dx, exe
        mov     bx, block
        int     21h
        jc      fail
        mov     ah, 62h                 ; bx = the game's PSP
        int     21h
        mov     es, bx
        mov     word [es:0ah], finished ; where it goes when it exits
        mov     [es:0ch], cs
        add     bx, 10h                 ; es = the game's code segment
        mov     es, bx
        mov     word [es:JOYCALL], 0c032h
        mov     byte [es:JOYCALL + 2], 90h
        mov     byte [es:HOOK], 9ah
        mov     word [es:HOOK + 1], hook
        mov     [es:HOOK + 3], cs
        mov     byte [es:HOOK + 5], 0c3h
        sub     bx, 10h
        mov     ds, bx
        mov     es, bx
        cli
        mov     ss, [cs:block + 16]
        mov     sp, [cs:block + 14]
        sti
        jmp     far [cs:block + 18]

fail:   mov     ax, 4c01h
        int     21h

finished:
        mov     ax, cs
        mov     ds, ax
        cli
        mov     ss, ax
        mov     sp, stack_top
        sti
        mov     ah, 4dh                 ; pass on the exit code
        int     21h
        mov     ah, 4ch
        int     21h

hook:   pushf
        push    ax
        push    bx
        push    cx
        push    dx
        push    si
        push    di
        push    bp
        mov     word [SHIELDS], 3eh
        mov     word [AMMO], 7ch
        mov     word [FUEL], 3e0h
        call    pilot
        pop     bp
        pop     di
        pop     si
        pop     dx
        pop     cx
        pop     bx
        pop     ax
        popf
        retf

pilot:  inc     word [cs:calls]
        mov     ax, [cs:calls]
        and     ax, 8
        shl     ax, 4                   ; 80h = fire
        mov     [CONTROL], ax
        mov     si, OBJECTS
        lea     di, [si + SIZE]
        mov     bp, 7fffh               ; bp = distance to the nearest
        xor     bx, bx                  ; bx = the nearest alien
.scan:  mov     ax, [di]
        test    ax, ax
        js      .found
        test    al, 4
        jz      .next
        mov     ax, [di + 6]
        sub     ax, [si + 6]
        cmp     ax, WIDTH / 2
        jl      .wrap
        sub     ax, WIDTH
.wrap:  cmp     ax, -(WIDTH / 2)
        jge     .abs
        add     ax, WIDTH
.abs:   mov     cx, ax
        test    cx, cx
        jns     .cmp
        neg     cx
.cmp:   cmp     cx, bp
        jae     .next
        mov     bp, cx
        mov     bx, di
        mov     dx, ax                  ; dx = how far to the right
.next:  add     di, SIZE
        jmp     .scan

.found: test    bx, bx
        jnz     .aim
        mov     ax, 8                   ; nobody around: fly on
        cmp     word [si + 10h], 2
        jae     .push
        mov     ax, 4
        jmp     .push
.aim:   mov     ax, 8
        test    dx, dx
        jns     .close
        mov     ax, 4
.close: cmp     bp, 48
        jae     .push
        test    dx, dx
        js      .left
        cmp     word [si + 10h], 4
        je      .vert
        jmp     .push
.left:  cmp     word [si + 10h], 0
        je      .vert
.push:  or      [CONTROL], ax
.vert:  test    bx, bx
        jz      .done
        mov     ax, [bx + 8]
        sub     ax, [si + 8]
        cmp     ax, -2
        jge     .down
        or      word [CONTROL], 1
        ret
.down:  cmp     ax, 2
        jle     .done
        or      word [CONTROL], 2
.done:  ret

calls:  dw      0
exe:    db      "STARB.EXE", 0
tail:   db      0, 13
block:  dw      0                       ; environment: ours
        dw      tail, 0
        dw      5ch, 0
        dw      6ch, 0
        dd      0                       ; the game's SS:SP
        dd      0                       ; the game's CS:IP
        times 256 db 0
stack_top:
end:
