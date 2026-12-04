; Click Game Start in the title menu of Power Dolls.

        org     100h

%ifndef SECONDS
%define SECONDS 20                      ; before the first event
%endif
HZ      equ     8                       ; 32768 Hz >> (RATE - 1)
RATE    equ     13
HOLD    equ     HZ / 4                  ; a quarter of a second
X       equ     250                     ; Game Start, in the game's
Y       equ     322                     ; 640x400 mouse coordinates

        jmp     install

events: db      SECONDS * HZ
        dw      1, 0, X, Y              ; move
        db      HOLD
        dw      2, 1, X, Y              ; left button down
        db      HOLD
        dw      4, 0, X, Y              ; left button up
        db      0

next:   dw      events                  ; the next event
countdown: db   SECONDS * HZ            ; ticks until then
reg_a:  db      0                       ; the clock's settings before
reg_b:  db      0
old33:  dd      0                       ; the mouse driver
handler: dd     0                       ; the game's mouse handler

mouse:  cmp     ax, 0ch                 ; set the handler
        jne     .chain
        mov     [cs:handler], dx
        mov     [cs:handler + 2], es
.chain: jmp     far [cs:old33]

rtc:    pusha
        push    ds
        push    es
        push    cs
        pop     ds
        mov     al, 0ch                 ; acknowledge the interrupt
        out     70h, al
        in      al, 71h
        cmp     byte [countdown], 0     ; already done
        je      .eoi
        dec     byte [countdown]
        jnz     .eoi
        mov     si, [next]
        cmp     word [handler + 2], 0   ; no handler yet
        je      .skip
        mov     ax, [si + 1]
        mov     bx, [si + 3]
        mov     cx, [si + 5]
        mov     dx, [si + 7]
        push    si
        xor     si, si                  ; no motion
        xor     di, di
        call    far [handler]
        pop     si
        push    cs
        pop     ds
.skip:  add     si, 9
        mov     [next], si
        mov     al, [si]
        mov     [countdown], al
        or      al, al
        jnz     .eoi
        mov     ah, [reg_a]             ; done: restore the clock
        mov     al, 0ah
        call    write_cmos
        mov     ah, [reg_b]
        mov     al, 0bh
        call    write_cmos
.eoi:   mov     al, 20h
        out     0a0h, al                ; slave PIC
        out     20h, al                 ; master PIC
        pop     es
        pop     ds
        popa
        iret

write_cmos:
        out     70h, al
        mov     al, ah
        out     71h, al
        ret

install:
        mov     ax, 3533h               ; hook the mouse driver
        int     21h
        mov     [old33], bx
        mov     [old33 + 2], es
        mov     ax, 2533h
        mov     dx, mouse
        int     21h
        mov     ax, 2570h               ; INT 70h is the clock's IRQ8
        mov     dx, rtc
        int     21h
        cli
        mov     al, 0ah                 ; save the clock's settings
        out     70h, al
        in      al, 71h
        and     al, 7fh                 ; without update-in-progress
        mov     [reg_a], al
        mov     al, 0bh
        out     70h, al
        in      al, 71h
        mov     [reg_b], al
        mov     ah, 20h | RATE          ; 32768 Hz time base, HZ interrupts
        mov     al, 0ah
        call    write_cmos
        mov     ah, [reg_b]
        or      ah, 40h                 ; enable the periodic interrupt
        mov     al, 0bh
        call    write_cmos
        mov     al, 0ch                 ; clear any pending interrupt
        out     70h, al
        in      al, 71h
        in      al, 0a1h                ; unmask IRQ8 on the slave PIC
        and     al, 0feh
        out     0a1h, al
        in      al, 21h                 ; and the cascade on the master
        and     al, 0fbh
        out     21h, al
        sti
        mov     dx, (install - $$ + 100h + 15) >> 4
        mov     ax, 3100h               ; stay resident
        int     21h
