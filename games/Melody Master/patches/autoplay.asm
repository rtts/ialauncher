; Play a random tune
;
; This loader picks one of the tunes in MUSIC\*\*.MEL, and puts three
; keys in the keyboard buffer: Enter closes the shareware notice, F3
; loads a tune and F4 plays it. F3 asks for the tune in a menu, which
; returns the number of the choice, and leaves its name in [2c62h].
; Replace that call:
;
;     original                          patched
;
;     3b98 push word [37ch]             3b98 call far menu
;     3b9c mov  di, 2cc6h               3b9d nop (7x)
;     3b9f push ds
;     3ba0 push di
;     3ba1 call 28dch
;     3ba4 mov  [37ch], ax              3ba4 mov  [37ch], ax
;
; The first time, `menu` changes to the directory of the tune and
; returns its name. It also puts the original code back, and returns
; to 3ba4h, so after that F3 shows the menu as usual. The game is
; already in MUSIC by then, and since there are no tunes in there,
; just directories, the number of the choice has to be 0: anything
; higher would be a directory.
;
; When the tune ends by itself, the program turns off the speaker. The
; loader makes it exit to DOS right after that, without cleaning up:
;
;     2cd1 call far nosound             2cd1 call far nosound
;     2cd6 cmp  byte [39bch], 0         2cd6 mov  ax, 4c00h
;                                       2cd9 int  21h

        org     100h

ENTRY   equ     921eh
MENU    equ     3b98h                   ; the call to the menu
THEEND  equ     2cd6h                   ; the tune has ended
CRT     equ     16dah                   ; the segment of Sound
CLOCK   equ     2cfh                    ; the clock of the timer, 1234ddh
CHOICE  equ     2c62h                   ; the name chosen in the menu
SAVED   equ     39c0h                   ; no need to ask "You sure?"

        cld
        mov     sp, stack_top
        mov     bx, (end - $$ + 100h + 15) / 16
        mov     ah, 4ah                 ; shrink to what we use
        int     21h
        mov     word [target], 0ffffh   ; count the tunes
        call    find
        mov     cx, 0ffffh
        sub     cx, [target]
        jz      .load
        push    cx
        xor     ax, ax                  ; dx = the timer
        int     1ah
        pop     cx
        mov     ax, dx
        xor     dx, dx
        div     cx
        mov     [target], dx            ; find a random one
        call    find
        mov     si, keys
.key:   lodsw
        mov     cx, ax
        jcxz    .load
        mov     ah, 5                   ; press the key
        int     16h
        jmp     .key

.load:  mov     [block + 4], cs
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
        mov     [entry + 2], bx
        cmp     byte [name], 0          ; no tunes
        je      .run
        mov     es, [block + 20]        ; es = the unpacker
        cmp     word [es:0], ENTRY      ; only patch the version we know
        jne     .run
        mov     word [es:0], hook
        mov     ax, cs
        sub     ax, bx                  ; the unpacker adds bx back
        mov     [es:2], ax
.run:   sub     bx, 10h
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

; Skip [target] tunes, and put the directory and the name of the next
; one in dir and name. If there aren't that many, [target] is what
; remains.
find:   mov     dx, dirs
        mov     ah, 1ah                 ; set the DTA
        int     21h
        mov     dx, alldirs
        mov     cx, 10h
        mov     ah, 4eh                 ; the first directory
        int     21h
        jc      .done
.dir:   test    byte [dirs + 15h], 10h
        jz      .next
        cmp     byte [dirs + 1eh], "."
        je      .next
        mov     si, dirs + 1eh
        mov     di, dir
.copy:  lodsb
        stosb
        test    al, al
        jnz     .copy
        dec     di
        push    di
        mov     si, tunes
        mov     cx, tunes_end - tunes
        rep     movsb
        mov     dx, files
        mov     ah, 1ah
        int     21h
        mov     dx, path
        xor     cx, cx
        mov     ah, 4eh                 ; the first tune
.file:  int     21h
        jc      .last
        sub     word [target], 1
        jc      .found
        mov     ah, 4fh                 ; the next tune
        jmp     .file
.last:  pop     di
        mov     dx, dirs
        mov     ah, 1ah
        int     21h
.next:  mov     ah, 4fh                 ; the next directory
        int     21h
        jnc     .dir
.done:  ret
.found: pop     di
        mov     byte [di], 0            ; just the directory
        mov     si, files + 1eh
        mov     di, name + 1
.name:  lodsb
        cmp     al, "."
        je      .done
        stosb
        inc     byte [name]
        jmp     .name

hook:   push    ax
        push    es
        mov     es, [cs:load]
        cmp     word [es:MENU + 9], 38e8h ; call 28dch
        jne     .run
        cmp     byte [es:MENU + 11], 0edh
        jne     .run
        cmp     word [es:THEEND], 3e80h ; cmp byte [39bch], 0
        jne     .run
        mov     byte [es:THEEND], 0b8h  ; mov ax, 4c00h
        mov     word [es:THEEND + 1], 4c00h
        mov     word [es:THEEND + 3], 21cdh ; int 21h
        mov     byte [es:MENU], 9ah     ; call far menu
        mov     word [es:MENU + 1], menu
        mov     [es:MENU + 3], cs
        mov     byte [es:MENU + 5], 90h
        mov     word [es:MENU + 6], 9090h
        mov     word [es:MENU + 8], 9090h
        mov     word [es:MENU + 10], 9090h
.run:   pop     es
        pop     ax
        jmp     far [cs:entry]

menu:   push    ds
        mov     byte [SAVED], 1
        push    ds
        pop     es
        push    cs
        pop     ds
        cld
        mov     si, name                ; choose the tune
        mov     di, CHOICE
        mov     cx, 9
        rep     movsb
        mov     es, [load]              ; put the original code back
        mov     si, original
        mov     di, MENU
        mov     cx, original_end - original
        rep     movsb
        mov     ax, [load]
        add     ax, CRT
        mov     es, ax
        cmp     word [es:CLOCK + 1], 34ddh
        jne     .chdir
        mov     word [es:CLOCK + 1], 69bah ; an octave lower, please
        mov     word [es:CLOCK + 4], 24h
.chdir: mov     dx, dir
        mov     ah, 3bh                 ; change to its directory
        int     21h
        pop     ds
        push    bp
        mov     bp, sp                  ; return after the original code
        mov     word [bp + 2], MENU + original_end - original
        pop     bp
        xor     ax, ax
        retf

original:
        db      0ffh, 36h, 7ch, 03h     ; push word [37ch]
        db      0bfh, 0c6h, 2ch         ; mov di, 2cc6h
        db      1eh, 57h                ; push ds, push di
        db      0e8h, 38h, 0edh         ; call 28dch
original_end:

keys:   dw      1c0dh, 3d00h, 3e00h, 0  ; Enter, F3, F4
load:   dw      0
entry:  dw      ENTRY, 0
target: dw      0
exe:    db      "MM.EXE", 0
alldirs: db     "MUSIC\*.*", 0
tunes:  db      "\*.MEL", 0
tunes_end:
name:   times 13 db 0                   ; starts with its length
path:   db      "MUSIC\"
dir:    times 24 db 0
dirs:   times 43 db 0
files:  times 43 db 0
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
