; Start the Space Demo in Microsoft Space Simulator.
;
; The demo can only be started from the Help menu, and SPACESIM.EXE accepts
; no command line option for it (only /DUMP). DOSBox's autotype cannot hold
; Alt while pressing another key, so this TSR presses Alt+H and then D
; about 10 seconds after it is loaded, once the game is up.
;
; It hooks the timer interrupt, which the game chains to, and feeds the keys
; through the keyboard controller with command 0xd2, so the game's own
; keyboard handler reads them from port 0x60 as real keystrokes. The bytes
; arrive untranslated, so they are scancode set 1:
;
;     key     press   release
;     Alt     0x38    0xb8
;     H       0x23    0xa3
;     D       0x20    0xa0

        org     100h

        jmp     init

old8:   dd      0
next:   dw      keys
delay:  dw      182                     ; ticks before the first key

int8:   pushf
        call    far [cs:old8]
        push    ax
        push    si
        mov     si, [cs:next]
        cmp     si, keys_end
        jae     .done
        dec     word [cs:delay]
        jnz     .done
        call    kbc_ready
        mov     al, 0d2h                ; next byte comes from the keyboard
        out     64h, al
        call    kbc_ready
        mov     al, [cs:si]
        out     60h, al
        mov     al, [cs:si+1]
        xor     ah, ah
        mov     [cs:delay], ax
        add     si, 2
        mov     [cs:next], si
.done:  pop     si
        pop     ax
        iret

kbc_ready:
        push    cx
        xor     cx, cx
.loop:  in      al, 64h
        test    al, 2                   ; input buffer full
        loopnz  .loop
        pop     cx
        ret

keys:   db      38h, 2                  ; Alt down, then wait 2 ticks
        db      23h, 2                  ; H down
        db      0a3h, 2                 ; H up
        db      0b8h, 18                ; Alt up, wait for the menu
        db      20h, 2                  ; D down
        db      0a0h, 1                 ; D up
keys_end:

init:   mov     ax, 3508h               ; get the timer vector
        int     21h
        mov     [old8], bx
        mov     [old8+2], es
        mov     ax, 2508h               ; set the timer vector
        mov     dx, int8
        int     21h
        mov     ax, 3100h               ; stay resident
        mov     dx, (init - $$ + 100h + 15) / 16
        int     21h
