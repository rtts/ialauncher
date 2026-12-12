; Turn the intro of SimCity 2000 into a WillTV player.
;
; WILLTV.EXE shows the four interviews with Will Wright from a menu,
; and ignores its command line. INTRO.EXE, built from the same source,
; plays the two parts of the intro movie without a menu and exits:
;
;     %sDATA\INTROA.SMK
;     %sDATA\INTROB.SMK
;
; Interview 1 to 4 has the same two parts, with names of the same
; length (phew!). So "channel 3" makes INTRO.EXE play WILL3A.SMK and
; WILL3B.SMK instead, and "channel 0" puts the intro back.
;
; The interviews are 320x240, and INTRO.EXE plays everything in the
; middle of VESA mode 101h, 640x480. Every channel switches it to mode
; 151h, 320x240, so the movies fill the screen. The modes are a table
; of numbers, widths and heights:
;
;     original                          patched
;
;     5209c dd 101h                     5209c dd 151h
;     52074 dd 640                      52074 dd 320
;     52088 dd 480                      52088 dd 240
;
; and the size the player asks for and centers the movie in:
;
;     102e3 push 640                    102e3 push 320
;     102e8 push 480                    102e8 push 240
;     102fb mov  eax, 640               102fb mov  eax, 320
;     10306 mov  eax, 480               10306 mov  eax, 240

        org     100h

        mov     al, [82h]               ; the first letter of the argument
        cmp     al, '1'
        jb      intro
        cmp     al, '4'
        ja      intro
        mov     [movie + 4], al
        jmp     open
intro:  mov     si, introa
        mov     di, movie
        mov     cx, 6
        rep     movsb
open:   mov     ax, 3d01h               ; open for writing
        mov     dx, exe
        int     21h
        jc      done
        mov     bx, ax
        mov     si, changes
next:   mov     ax, 4200h               ; move to the next change
        mov     cx, [si]
        mov     dx, [si + 2]
        int     21h
        mov     ah, 40h                 ; make it
        mov     cx, [si + 4]
        mov     dx, [si + 6]
        int     21h
        add     si, 8
        cmp     si, part
        jne     .same
        mov     byte [movie + 5], 'B'   ; the second part
.same:  cmp     si, changes_end
        jb      next
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

exe:    db      "INTRO.EXE", 0
introa: db      "INTROA"
movie:  db      "WILL?A"
mode:   dw      151h
width:  dw      320
height: dw      240

%macro change 3
        dw      (%1) >> 16, (%1) & 0ffffh, %2, %3
%endmacro

changes:
        change  83940h, 2, mode         ; 5209ch
        change  83918h, 2, width        ; 52074h
        change  8392ch, 2, height       ; 52088h
        change  48b88h, 2, width        ; 102e4h
        change  48b8dh, 2, height       ; 102e9h
        change  48ba0h, 2, width        ; 102fch
        change  48babh, 2, height       ; 10307h
        change  820d5h, 6, movie        ; 50831h
part:
        change  820eah, 6, movie        ; 50846h
changes_end:
