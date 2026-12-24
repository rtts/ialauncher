; Step through the intro
;
; Usage: autoplay [1]
;
; "Press any key to begin Tobiah's Quest" often ignores the keyboard,
; because it's too busy drawing colors. Only a key that arrives
; between two redraws counts.
;
; The game is written in QuickBASIC, and INKEY$ calls int 16h to see
; if there's a key. So hook int 16h, and look at the stack to see
; who's asking. This is what's on it, from the top:
;
;     ip cs flags  di si bp flags si bx     the runtime
;     7408h  dx  2e13h  bp                  INKEY$
;     offset segment                        the caller of INKEY$
;
; When the caller is the shareware screen, insert space right away.
;
; All other screens of the intro use a routine that waits for a key or
; a mouse click. With "1" as its argument, the loader presses space
; when that has been waiting for 5 seconds. The rest of the game uses
; the same routine, so also look at who called it: BASIC's bp points
; to its frame, with the return address at bp + 2. The intro calls it
; from 2660h - 429ch, in the same segment.

        org     100h

SCREEN  equ     42e9h                   ; shareware screen, after INKEY$
WAITER  equ     4487h                   ; wait for a key, after INKEY$
INTRO   equ     2665h                   ; after the intro's first wait
LAST    equ     42a1h                   ; after the intro's last wait
SPACE_  equ     3920h
DELAY   equ     91                      ; 5 seconds, in timer ticks

        cld
        mov     sp, stack_top
        cmp     byte [80h], 2           ; is our argument "1"?
        jb      .hook
        cmp     byte [82h], '1'
        jne     .hook
        inc     byte [demo]
.hook:  mov     bx, (end - $$ + 100h + 15) / 16
        mov     ah, 4ah                 ; shrink to what we use
        int     21h
        mov     ax, 3516h
        int     21h
        mov     [old], bx
        mov     [old + 2], es
        mov     ax, 2516h
        mov     dx, int16
        int     21h
        mov     ax, cs
        mov     es, ax
        mov     [block + 4], ax
        mov     [block + 8], ax
        mov     [block + 12], ax
        mov     ax, 4b00h               ; run the game
        mov     dx, exe
        mov     bx, block
        int     21h
        mov     ax, cs
        cli
        mov     ss, ax
        mov     sp, stack_top
        sti
        lds     dx, [cs:old]
        mov     ax, 2516h
        int     21h
        mov     ah, 4dh                 ; pass on the exit code
        int     21h
        mov     ah, 4ch
        int     21h

int16:  push    bp
        mov     bp, sp
        push    ax
        and     ah, 0efh                ; is there a key? (01h or 11h)
        cmp     ah, 1
        jne     .done
        cmp     word [bp + 20], 7408h   ; is it INKEY$ that's asking?
        jne     .done
        cmp     word [bp + 24], 2e13h
        jne     .done
        cmp     word [bp + 28], SCREEN
        je      .press
        cmp     byte [cs:demo], 0
        je      .done
        cmp     word [bp + 28], WAITER
        jne     .done

        push    bx
        push    dx
        push    ds
        xor     ax, ax
        mov     ds, ax
        mov     dx, [46ch]              ; dx = the timer
        mov     bx, [bp + 26]
        mov     ax, [ss:bx + 4]         ; who's waiting?
        cmp     ax, [bp + 30]
        jne     .no
        mov     ax, [ss:bx + 2]
        cmp     ax, INTRO
        jb      .no
        cmp     ax, LAST
        ja      .no
        cmp     ax, [cs:screen]
        je      .same
        mov     [cs:screen], ax         ; it's the next screen
        mov     [cs:since], dx
.same:  sub     dx, [cs:since]
        cmp     dx, DELAY               ; carry = not yet
        jmp     .pop
.no:    stc
.pop:   pop     ds
        pop     dx
        pop     bx
        jc      .done

.press: push    cx
        mov     ah, 5                   ; put a key in the buffer
        mov     cx, SPACE_
        pushf
        call    far [cs:old]
        pop     cx
.done:  pop     ax
        pop     bp
        jmp     far [cs:old]

exe:    db      "TOBIAH.EXE", 0
tail:   db      0, 13
demo:   db      0
screen: dw      0                       ; who was waiting last
since:  dw      0                       ; and since when
old:    dd      0
block:  dw      0                       ; 0 = copy our environment
        dw      tail, 0
        dw      5ch, 0
        dw      6ch, 0
        times 256 db 0
stack_top:
end:
