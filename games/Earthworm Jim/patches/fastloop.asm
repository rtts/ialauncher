; Shorten the attract loop of Earthworm Jim
;
; The title screen waits for 1200 ticks, at 40 ticks per second. Then
; it scrolls up through the credits, one pixel per tick, and starts
; the next demo when it reaches the top. This loader runs the game
; with less ticks.
;
; The game counts the ticks on the title screen at [952e2]. While the
; credits scroll, it keeps setting that counter to zero for no
; apparent reason. The patch compares it to a limit instead. The
; decrement that follows leaves the carry flag alone, so the jump can
; come after it:
;
;     original                             patched
;
;     39b4e cmp dword [952e2], 1200        39b4e cmp dword [952e2], 310
;     ...                                  ...
;     39bb6 cmp dword [6b034], 0           39bb6 cmp dword [6b034], 0
;     39bbd jng 39bd4   ; next demo        39bbd jng 39bd4
;     39bbf mov dword [952e2], 0           39bbf cmp dword [952e2], 620
;     39bc9 dec dword [6b034]              39bc9 dec dword [6b034]
;     39bcf leave                          39bcf jc  39be5   ; return
;     39bd0 pop edx                        39bd1 nop
;     39bd1 pop ecx                        39bd2 nop
;     39bd2 pop ebx                        39bd3 nop
;     39bd3 ret
;     39bd4 ...         ; next demo        39bd4 ...
;
; EWJ1.EXE is a DOS/4G executable. Its code object is loaded at 10000h
; and starts at file offset 41854h.
;
; The loader leaves the file alone. DOS/4G reads it with INT 21h,
; function 3Fh. The loader hooks that and changes the bytes as they
; pass by, until it has seen all of them.

        org     100h

TICKS   equ     290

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

int21:  cmp     ah, 3fh                 ; read from a file
        jne     .chain
        cmp     byte [cs:left], 0       ; all done
        jne     .read
.chain: jmp     far [cs:dos]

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
        jc      .done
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
.done:  pop     es
        pop     ds
        popad
        clc
.ret:   sti
        retf    2

%macro  patch   3                       ; address, original, patched
        dd      %1 - 10000h + 41854h
        db      %2, %3
%endmacro

patches:
        patch   39b54h, 0b0h, TICKS & 0ffh
        patch   39b55h, 04h, TICKS >> 8
        patch   39bbfh, 0c7h, 81h              ; mov -> cmp
        patch   39bc0h, 05h, 3dh
        patch   39bc5h, 0, (2 * TICKS) & 0ffh
        patch   39bc6h, 0, (2 * TICKS) >> 8
        patch   39bcfh, 0c9h, 72h              ; jc
        patch   39bd0h, 5ah, 39be5h - 39bd1h
        patch   39bd1h, 59h, 90h               ; nop
        patch   39bd2h, 5bh, 90h
        patch   39bd3h, 0c3h, 90h
.end:

left:   db      (patches.end - patches) / 6
exe:    db      "EWJ1.EXE", 0
params: dw      0                       ; same environment
        dw      80h, 0                  ; same command line
        dw      5ch, 0
        dw      6ch, 0
dos:    dd      0

        absolute $
        resb    256
stack:
