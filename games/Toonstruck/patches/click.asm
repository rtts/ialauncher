; Click the left mouse button once, at X, Y, after SECONDS seconds.

        org     100h

%ifndef SECONDS
%define SECONDS 60
%endif
%ifndef X
%define X 320
%endif
%ifndef Y
%define Y 200
%endif
HOLD    equ     5                       ; ticks the button stays down

        jmp     install

mouse:  dd      0                       ; the mouse driver
timer:  dd      0                       ; the previous timer handler
handler: dd     0                       ; the game's mouse handler
countdown: dw   SECONDS * 182 / 10      ; ticks until the release
down:   db      0                       ; the left button is down

int33:  cmp     ax, 3                   ; get the position and buttons
        je      .poll
        cmp     ax, 0ch                 ; set the handler
        jne     .chain
        mov     [cs:handler], dx
        mov     [cs:handler + 2], es
.chain: jmp     far [cs:mouse]

.poll:  pushf
        call    far [cs:mouse]
        cmp     byte [cs:down], 0
        je      .iret
        or      bx, 1                   ; left down
        mov     cx, X
        mov     dx, Y
.iret:  iret

int1c:  cmp     word [cs:countdown], 0  ; already done
        je      .chain
        dec     word [cs:countdown]
        cmp     word [cs:countdown], HOLD
        je      .press
        cmp     word [cs:countdown], 0
        je      .release
.chain: jmp     far [cs:timer]

.press: pusha
        mov     ax, 4                   ; move the pointer there
        mov     cx, X
        mov     dx, Y
        pushf
        call    far [cs:mouse]
        mov     byte [cs:down], 1
        mov     ax, 2                   ; left pressed
        mov     bx, 1                   ; left down
        call    event
        popa
        jmp     .chain

.release:
        pusha
        mov     byte [cs:down], 0
        mov     ax, 4                   ; left released
        xor     bx, bx                  ; nothing down
        call    event
        popa
        jmp     .chain

; Call the game's handler with event ax and buttons bx, at X, Y.
event:  cmp     word [cs:handler + 2], 0 ; no handler
        je      .done
        push    ds
        push    es
        mov     cx, X
        mov     dx, Y
        xor     si, si
        xor     di, di
        call    far [cs:handler]
        pop     es
        pop     ds
.done:  ret

; Everything from here on is freed when the TSR stays resident.
install:
        mov     ax, 3533h               ; get the mouse driver
        int     21h
        mov     [mouse], bx
        mov     [mouse + 2], es
        mov     ax, 2533h               ; and put this in front of it
        mov     dx, int33
        int     21h
        mov     ax, 351ch               ; the same for the timer
        int     21h
        mov     [timer], bx
        mov     [timer + 2], es
        mov     ax, 251ch
        mov     dx, int1c
        int     21h
        mov     dx, (install - $$ + 100h + 15) >> 4
        mov     ax, 3100h               ; stay resident
        int     21h
