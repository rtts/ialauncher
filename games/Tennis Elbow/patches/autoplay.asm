; Make Tennis Elbow play against itself, or not
;
; Usage: autoplay [1]
;
; Tennis Elbow doesn't have a demo, but both players can be controlled
; by the computer. The menus save this in TENNIS.CFG:
;
;     9ah   Player 1: 1 = human, 2 = CPU
;     24ah  Game type: 0 = training, 1 = match
;
; With "1" as its argument, this program selects a match, with a CPU
; player. Otherwise, it only makes player 1 human again.

        org     100h

PLAYER  equ     9ah
TYPE    equ     24ah

        mov     ax, 3d02h               ; open for reading and writing
        mov     dx, config
        int     21h
        jc      .exit
        mov     bx, ax
        cmp     byte [80h], 2           ; is our argument "1"?
        jb      .human
        cmp     byte [82h], '1'
        jne     .human
        mov     dx, TYPE
        mov     si, one
        call    write
        mov     si, two
        jmp     .player
.human: mov     si, one
.player:
        mov     dx, PLAYER
        call    write
        mov     ah, 3eh                 ; close
        int     21h
.exit:  mov     ax, 4c00h
        int     21h

; Write the byte at si to offset dx
write:  mov     ax, 4200h
        xor     cx, cx
        int     21h
        mov     ah, 40h
        mov     cx, 1
        mov     dx, si
        int     21h
        ret

config: db      "TENNIS.CFG", 0
one:    db      1
two:    db      2
