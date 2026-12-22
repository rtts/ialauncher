; Start the Tennis Cup demo, with judges, without showing the menus
;
; After choosing the video card, the game shows its logo, its title
; screen, the main menu, and a menu with and without judges. This loader
; skips the first two, and makes the menus choose by themselves:
;
;     original                          patched
;
;     1c6f call 0dbfeh                  1c6f nop (3x)
;     1cb1 cmp  byte [0c90h], 0         1cb1 jmp  1cdch
;     1cdf call 50b5h                   1cdf jmp  1d7eh
;     1d84 call 0dbfeh                  1d84 nop (3x)
;     adf2 mov  word [3a38h], 0         adf2 mov  word [3a38h], 3
;     af02 call 0dc3ah                  af02 mov  al, 10h
;     cfeb mov  word [3a38h], 0         cfeb mov  word [3a38h], 1
;     d088 call 0dc3ah                  d088 mov  al, 10h
;
; [3a38h] is the selected item: DEMO is number 3 in the main menu, and
; WITH JUDGES is number 1 in the other. 0dc3ah reads the keyboard, and
; 10h is Enter. The menus read it while they draw the selected item, and
; only show what they drew afterwards, so they never appear. 0dbfeh just
; waits for two seconds.
;
; When the demo is over, the game goes back to 1c75h to show its logo,
; so the next demo starts instead.
;
; The random numbers depend on [3c82h], which is always 0 at first, and
; on the time spent in the menus. Now that there is none, the loader
; puts the time of day there, to get a different demo every time.
;
; The loader loads TENIS.EXE with DOS function 4B01h (load but don't
; run), patches it in memory and jumps to its entry point. It stays in
; memory as the parent.

        org     100h

CODE    equ     525h                    ; the game's segments
DATA    equ     0fah
SEED    equ     3c82h

        cld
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
        push    bx
        add     bx, 10h + CODE
        mov     es, bx
        mov     si, patches             ; only patch the version we know
.check: lodsw
        test    ax, ax
        jz      .patch
        mov     di, ax
        mov     cx, 3
        repe    cmpsb
        jne     .run
        add     si, 3
        jmp     .check
.patch: mov     si, patches
.next:  lodsw
        test    ax, ax
        jz      .seed
        mov     di, ax
        add     si, 3
        mov     cx, 3
        rep     movsb
        jmp     .next
.seed:  sub     bx, CODE - DATA
        mov     es, bx
        xor     ax, ax                  ; dx = the timer
        int     1ah
        mov     [es:SEED], dx
.run:   pop     bx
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

; The address, the original bytes, and the patched bytes
patches:
        dw      1c6fh
        db      0e8h, 8ch, 0bfh,        90h, 90h, 90h
        dw      1cb1h
        db      80h, 3eh, 90h,          0ebh, 29h, 90h
        dw      1cdfh
        db      0e8h, 0d3h, 33h,        0e9h, 9ch, 00h
        dw      1d84h
        db      0e8h, 77h, 0beh,        90h, 90h, 90h
        dw      0adf4h
        db      38h, 3ah, 0,            38h, 3ah, 3
        dw      0af02h
        db      0e8h, 35h, 2dh,         0b0h, 10h, 90h
        dw      0cfedh
        db      38h, 3ah, 0,            38h, 3ah, 1
        dw      0d088h
        db      0e8h, 0afh, 0bh,        0b0h, 10h, 90h
        dw      0

exe:    db      "TENIS.EXE", 0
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
