; Play the demos right away
;
; Supaplex already has a demo mode: the main menu counts its frames in
; [0ba53h], starting at 0ef98h, and when the count overflows after
; 4200 frames (about a minute), it plays one of the ten demos at
; random. Moving the mouse starts the count over.
;
;     48f2  mov  word [0ba53h], 0ef98h  ; entering the menu
;     ...
;     4946  inc  word [0ba53h]          ; every frame
;     494a  jnz  494fh
;     494c  call 33cdh                  ; play a random demo
;
; This loader starts the count at 0ffffh instead, so the menu plays a
; demo as soon as it appears, and when a demo ends, the next one
; starts. Moving the mouse still sets the count to 0ef98h, so you can
; take over.
;
; Before the menu, the game asks for the code at a random position in
; the manual. This copy is already cracked: the jump after the check
; goes to the next instruction, so any three digits will do. But it
; still waits for them, so the loader skips the check altogether:
;
;     original                          patched
;
;     87e9  push es                     87e9  mov  byte [0d9bh], 1
;     87ea  push ds                     87ee  ret
;     87eb  mov  si, 8580h
;     ...
;     89c3  cmp  cx, [0de34h]           ; the right code?
;     89c7  jnz  89c9h                  ; cracked
;     89c9  mov  byte [0d9bh], 1        ; passed (but never read)
;     89ce  ret
;
; The check starts with a checksum of the code, but it ignores the
; result, so the patches don't upset it.
;
; SUPAPLEX.EXE is packed with EXEPACK, so the code above doesn't exist
; until the unpacker has run. The unpacker's header, at the start of
; the entry segment, holds the real entry point 36c2h:0. When it's
; done, the unpacker adds the load segment to the 36c2h and jumps
; there:
;
;     00ed  add  [2], ax                ; ax = the load segment
;     ...
;     0103  jmp  far [cs:bx]            ; bx = 0
;
; The loader loads the game with DOS function 4B01h (load but don't
; run) and changes that header so the jump ends up at its hook, which
; patches the unpacked code and jumps to the real entry point. It
; stays in memory as the parent.

        org     100h

CODE    equ     36c2h                   ; the game's code segment
COUNT   equ     48f2h + 4               ; the 0ef98h in the menu
CHECK   equ     87e9h                   ; the code check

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
        add     bx, 10h                 ; bx = the load segment
        mov     [load], bx
        mov     es, [block + 20]        ; es = the unpacker
        mov     word [es:0], hook
        mov     ax, cs
        sub     ax, bx                  ; the unpacker adds bx back
        mov     [es:2], ax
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

hook:   push    ax
        push    es
        mov     ax, [cs:load]
        add     ax, CODE
        mov     [cs:entry + 2], ax
        mov     es, ax
        cmp     word [es:COUNT], 0ef98h ; only patch the version we know
        jne     .run
        cmp     word [es:CHECK], 1e06h
        jne     .run
        mov     word [es:COUNT], 0ffffh
        mov     word [es:CHECK], 06c6h  ; mov byte [0d9bh], 1
        mov     word [es:CHECK + 2], 0d9bh
        mov     word [es:CHECK + 4], 0c301h ; ret
.run:   pop     es
        pop     ax
        jmp     far [cs:entry]

load:   dw      0
entry:  dw      0, 0
exe:    db      "SUPAPLEX.EXE", 0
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
