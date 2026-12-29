        org     100h

IMAGE           equ     20a0h
PROTECTION      equ     18aabh
SET_MOUSE       equ     18cc6h
SHOW_SCREEN     equ     18cech
RETURN          equ     19e9eh

CORRECT_CODE    equ     4
ENTERED_CODE    equ     0ch

%macro  patch 2
        dd      IMAGE + %1
        dw      %2.end - %2
        dw      %2
%endmacro

        mov     ax, 3d01h
        mov     dx, exe
        int     21h
        jc      .exit
        mov     bx, ax
        mov     si, patches
.patch: mov     ax, 4200h
        mov     dx, [si]
        mov     cx, [si + 2]
        int     21h
        mov     ah, 40h
        mov     cx, [si + 4]
        mov     dx, [si + 6]
        int     21h
        add     si, 8
        cmp     si, patches.end
        jb      .patch
        mov     ah, 3eh
        int     21h
.exit:  ret

patches:
        patch   PROTECTION, pass
        patch   SHOW_SCREEN, skip
.end:

pass:   xor     ax, ax
        mov     es, ax
        mov     [es:CORRECT_CODE], al
        mov     [es:ENTERED_CODE], al
        jmp     near $ + SET_MOUSE - PROTECTION - ($ - pass)
.end:

skip:   jmp     near $ + RETURN - SHOW_SCREEN
.end:

exe:    db      "LOADER.EXE", 0
