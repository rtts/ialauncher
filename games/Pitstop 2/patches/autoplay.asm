; Start a race against the computer

        org     100h

        mov     sp, 1000h
        mov     bx, 100h
        mov     ah, 4ah
        int     21h
        mov     ax, 4b01h
        mov     dx, exe
        mov     bx, block
        int     21h
        cmp     byte [82h], '1'
        jne     run
        mov     es, [block + 14h]
        mov     si, section.race.start
        mov     di, 80dh
        mov     cx, SIZE
        rep     movsb
run:    jmp     far [block + 12h]

exe:    db      "PITSTOP2.EXE", 0
block:  times 16h db 0

section race vstart=80dh

        mov     word [4c0h], 1
        mov     word [4c8h], 1
        mov     word [4aeh], 78h
        mov     word [4b0h], 87h
        mov     word [4b2h], 96h
        mov     word [4b6h], 3
        mov     word [542h], 0
        mov     ax, [110h]
        mov     [128h], ax
        mov     [124h], ax
        mov     [126h], ax
        call    12d9h
        call    3aa0h
        jmp     0ee5h
SIZE    equ     $ - $$
