; Shorten the attract loop of Earthworm Jim 2
;
; The title screen waits for 1800 ticks, at 60 ticks per second. Then
; it scrolls up through the credits, one pixel per tick, waits for 60
; more ticks at the top, and starts the next demo. This loader runs
; the game with both counters reduced.
;
; Both waits count down at [983fd]. The patch changes their initial
; values, and lets the second one run while the credits scroll:
;
;     original                             patched
;
;     340e1 mov dword [983fd], 1800        340e1 mov dword [983fd], 480
;     ...                                  ...
;     339aa mov dword [983fd], 60          339aa mov dword [983fd], 480
;
;     3401c cmp dword [6ce34], 241         3401c cmp dword [6ce34], 241
;     34026 jng 3402f                      34026 jng 3402f
;     34028 dec dword [6ce34]              34028 dec dword [6ce34]
;     3402e ret                            3402e nop
;     3402f dec dword [983fd]              3402f dec dword [983fd]
;     34035 jnz 34048   ; return           34035 jnz 34048
;     ...               ; next demo        ...
;
; Moving through the menu still sets the first wait to 1800 ticks, so
; the demos don't cut in on someone who is using it.
;
; EWJ2.EXE is a DOS/4G executable. Its code object is loaded at 10000h
; and starts at file offset 4ca54h.
;
; The game runs from the CD, so the loader leaves the file alone.
; DOS/4G reads it with INT 21h, function 3Fh. The loader hooks that
; and changes the bytes as they pass by. DOS/4G reads this part of the
; file twice, and only runs what it read the second time, so the
; loader goes on until it has seen all of the bytes and the file is
; closed.

        org     100h

TICKS   equ     316

        mov     sp, stack
        mov     ah, 4ah                 ; free the rest of the memory
        mov     bx, (stack - $$ + 100h + 15) >> 4
        int     21h
        mov     ax, 3521h               ; hook DOS
        int     21h
        mov     [dos], bx
        mov     [dos + 2], es
        mov     ax, 2521h
        mov     dx, int21
        int     21h
        mov     [params + 4], cs
        mov     [params + 8], cs
        mov     [params + 12], cs
        push    cs
        pop     es
        mov     ax, 4b00h               ; run the game
        mov     dx, exe
        mov     bx, params
        int     21h
        cli
        mov     ax, cs
        mov     ss, ax
        mov     sp, stack
        sti
        lds     dx, [cs:dos]            ; unhook DOS
        mov     ax, 2521h
        int     21h
        mov     ax, 4c00h
        int     21h

int21:  cmp     ah, 3eh                 ; close a file
        je      .close
        cmp     ah, 3fh                 ; read from a file
        jne     .chain
        cmp     byte [cs:done], 0
        je      .read
.chain: jmp     far [cs:dos]

.close: cmp     byte [cs:left], 0       ; not all seen yet
        jg      .chain
        mov     byte [cs:done], 1
        jmp     .chain

.read:  pushf
        call    far [cs:dos]
        jc      .ret
        pushad
        push    ds
        push    es
        push    ds
        pop     es
        push    cs
        pop     ds
        mov     di, dx                  ; es:di = buffer
        movzx   ebp, ax                 ; ebp = bytes read
        mov     ax, 4201h               ; get the file position
        xor     cx, cx
        xor     dx, dx
        pushf
        call    far [dos]
        jc      .pop
        shl     edx, 16
        mov     dx, ax
        sub     edx, ebp                ; edx = where the read started
        mov     si, patches
        cld
.next:  lodsd                           ; file offset
        mov     ecx, eax
        lodsw                           ; al = original, ah = patched
        sub     ecx, edx
        cmp     ecx, ebp
        jae     .skip                   ; not in this buffer
        mov     bx, di
        add     bx, cx
        cmp     [es:bx], al
        jne     .skip
        mov     [es:bx], ah
        dec     byte [left]
.skip:  cmp     si, patches.end
        jb      .next
.pop:   pop     es
        pop     ds
        popad
        clc
.ret:   sti
        retf    2

%macro  patch   3                       ; address, original, patched
        dd      %1 - 10000h + 4ca54h
        db      %2, %3
%endmacro

patches:
        patch   340e7h, 08h, TICKS & 0ffh
        patch   340e8h, 07h, TICKS >> 8
        patch   339b0h, 3ch, TICKS & 0ffh
        patch   339b1h, 0, TICKS >> 8
        patch   3402eh, 0c3h, 90h              ; ret -> nop
.end:

left:   db      (patches.end - patches) / 6
done:   db      0
exe:    db      "EWJ2.EXE", 0
params: dw      0                       ; same environment
        dw      80h, 0                  ; same command line
        dw      5ch, 0
        dw      6ch, 0
dos:    dd      0

        absolute $
        resb    256
stack:
