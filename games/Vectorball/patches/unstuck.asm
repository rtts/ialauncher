; Finish what Jake started
;
; It is the 2nd of June, 1988. The night is warm, the coffee is cold,
; and a programmer named Jake is about to ship Vectorball. He has
; already typed his farewell into the executable:
;
;     HI TO MUM AND DAD
;     TO PHIL,DAVE,DAVE
;     PAV,LIZ AT HOME
;     AND TO AL,BAZ,REG
;     TANIA AND SARAH
;     HOPE YOU LIKE IT!
;     JAKE 2/6/88
;
; But something stirs on the monitor. Two robots, left to play against
; each other, are caught in a loop. They chase. They bump. They score.
; They chase, bump and score again, exactly as before. There is no
; malice in it, and no randomness either: they will do this until the
; sun burns out, or until somebody presses Escape.
;
; "Not on my watch," says Jake, and he forges a weapon. A counter
; shall witness every collision! And when it has reached the number
; 10, madness shall take the robots: up shall be down, and down shall
; be up.
;
;     17e9:  cmp     word [0cf10h], 10       ; had enough?
;     17ee:  jl      17f6h
;     17f0:  mov     word [0ce7dh], 4        ; then go mad for a moment
;     17f6:  cmp     word [0ce7dh], 0
;     17fb:  jng     1805h
;     17fd:  xor     al, bl                  ; swap up and down
;     17ff:  and     al, 1fh
;     1801:  dec     word [0ce7dh]
;     1805:  ret
;
; It is beautiful. He assembles it, he ships it, but... it never runs.
; For elsewhere, once per frame, Time itself heals all wounds:
;
;     1d59:  dec     word [0cf10h]           ; forgive
;     ...
;     1d9b:  inc     word [0cf10h]           ; remember
;
; One step forward, one step back. The counter climbs to one, and
; falls, and climbs to one. Ten might as well be the moon. The Berlin
; Wall falls. The robots chase, bump and score. The millennium turns.
; They chase, bump and score. Empires, floppy disks and Jake's
; hairline pass into history.
;
; Until, on Christmas Day, 38 years later, a stranger opens the
; executable, blows the dust off the counter, and lowers the ten to a
; one. The weapon fires at last! The robots reel! They stagger out of
; their loop, blinking, free... and straight into another one. For
; their madness was as predictable as their sanity.
;
; Then the stranger sees it. At 733dh, a second counter. It has ticked
; since 1988, sixty times a second, and in the entire program, nothing
; has ever asked it for the time. Had Jake left it there for this?
; Nobody knows. The stranger lays the old weapon to rest, and in its
; grave, in the very same 29 bytes, plants something Jake's robots
; never had: doubt.
;
;     17e9:  push    ax                      ; the player's decision
;     17ea:  mov     ax, [733dh]             ; ask the forgotten counter
;     ...                                    ; stir (x * 25173 + 13849)
;     17fb:  cmp     cl, 8                   ; 8 times in 256,
;     17fe:  jae     1802h
;     1800:  xor     al, 0fh                 ; do the exact opposite
;     1802:  ret
;
; It lasts a single frame, and only computer players have it. No two
; matches will ever be the same again, because this patch also winds
; the counter with the time of day, every time the game starts.
;
;     file offset   original                patched
;
;     0x19e9        the weapon (17e9h)      doubt
;     0x9d9d        0 (733dh)               the time
;
; You may rest now, Jake. It's finished.

        org     100h

        mov     ax, 3d01h               ; open, write only
        mov     dx, fname
        int     21h
        jc      done
        xchg    bx, ax                  ; bx = file handle
        mov     ah, 0                   ; ticks since midnight
        int     1ah
        mov     [seed], dx
        mov     dx, 19e9h
        mov     si, doubt
        mov     di, doubt_end - doubt
        call    write
        mov     dx, 9d9dh
        mov     si, seed
        mov     di, 2
        call    write
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

write:  mov     ax, 4200h               ; seek to dx from the start
        xor     cx, cx
        int     21h
        mov     ah, 40h                 ; write di bytes from si
        mov     cx, di
        mov     dx, si
        int     21h
        ret

doubt:  push    ax
        mov     ax, [733dh]
        mov     cx, 25173
        mul     cx
        add     ax, 13849
        mov     [733dh], ax
        mov     cl, ah
        pop     ax
        cmp     cl, 8
        jae     .ret
        xor     al, 0fh
.ret:   ret
        times 29 - ($ - doubt) nop
doubt_end:

seed:   dw      0
fname:  db      "VEC.EXE", 0
