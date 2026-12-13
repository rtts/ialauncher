; Click through the title menu and player dialogs

        org     100h

%ifndef SECONDS
%define SECONDS 8                       ; before the first event
%endif
HZ      equ     8                       ; 32768 Hz >> (RATE - 1)
RATE    equ     13
GAP     equ     2 * HZ                  ; between clicks
HOLD    equ     HZ / 4                  ; a quarter of a second
KEY     equ     8000h

%macro  click   2
        db      GAP
        dw      1, %1, %2
        db      HOLD
        dw      0, %1, %2
%endmacro

%macro  type    1-*
%rep    %0
        db      1
        dw      KEY, %1, 0
%rotate 1
%endrep
%endmacro

        jmp     install

events: db      SECONDS * HZ - GAP
        dw      0, 160, 100
        click   160, 100                ; title screen
        click   135, 74                 ; Spielstart
        click   205, 66                 ; Vorname
        type    2ah, 1eh, 9eh, 0aah, 31h, 0b1h, 31h, 0b1h, 1eh, 9eh
        type    1ch, 9ch                ; Anna, Enter
        type    2ah, 1fh, 9fh, 0aah, 2eh, 0aeh, 23h, 0a3h, 32h, 0b2h
        type    17h, 97h, 20h, 0a0h, 14h, 94h
        type    1ch, 9ch                ; Schmidt, Enter
        click   175, 113                ; OK
        click   200, 100                ; Frau
        db      0

next:   dw      events                  ; the current event
countdown: db   SECONDS * HZ - GAP      ; ticks until the next one
polled: db      0                       ; the game asked since the last tick
buttons: dw     0                       ; what the mouse reports
x:      dw      160
y:      dw      100
reg_a:  db      0                       ; the clock's settings before
reg_b:  db      0
old33:  dd      0                       ; the mouse driver

mouse:  cmp     ax, 3                   ; get position and buttons
        jne     .chain
        cmp     byte [cs:countdown], 0  ; done
        je      .chain
        mov     byte [cs:polled], 1
        mov     bx, [cs:buttons]
        mov     cx, [cs:x]
        mov     dx, [cs:y]
        iret
.chain: jmp     far [cs:old33]

rtc:    pusha
        push    ds
        push    cs
        pop     ds
        mov     al, 0ch                 ; acknowledge the interrupt
        out     70h, al
        in      al, 71h
        cmp     byte [countdown], 0     ; already done
        je      .eoi
        mov     si, [next]
        cmp     word [si + 8], 1        ; only clicks need the mouse
        jne     .tick
        cmp     byte [polled], 0        ; the game is busy, so wait
        je      .eoi
.tick:  mov     byte [polled], 0
        dec     byte [countdown]
        jnz     .eoi
        mov     si, [next]
        add     si, 7
        mov     [next], si
        mov     ax, [si + 1]
        cmp     ax, KEY
        je      .key
        mov     [buttons], ax
        mov     ax, [si + 3]
        mov     [x], ax
        mov     ax, [si + 5]
        mov     [y], ax
        jmp     .later
.key:   in      al, 64h                 ; wait for the controller
        test    al, 2
        jnz     .key
        mov     al, 0d2h                ; as if from the keyboard
        out     64h, al
.ready: in      al, 64h
        test    al, 2
        jnz     .ready
        mov     al, [si + 3]
        out     60h, al
.later: mov     al, [si + 7]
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
