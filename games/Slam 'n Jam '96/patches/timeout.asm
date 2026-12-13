; Restore lost attract mode
;
; Like the PlayStation version, this PC port includes code that plays
; one of four recorded matches from REPLAY\DEM1-4.BIN when the main
; menu is left alone for 1800 ticks. Except that it's broken.
;
; The menu counts ticks against a copy of the clock, which only some
; tasks of the game's background loop update. On the PlayStation, the
; background movie probably ran in hardware while the loop sat idle
; and kept the copy current. The PC port decodes FRAMES\FRAMES.CMP in
; a task of its own, which doesn't update the copy, so the timeout
; never expires.
;
; The patch makes the menu read the clock directly. DOS/4GW fills in
; absolute addresses at load time, so it changes six fixup records
; rather than the code. The fixups store targets relative to the data
; object at 70000h. The clock advances once per menu frame, so 1800
; ticks last two loops of the backdrop. The patch halves that to one.
;
;     file   code                               original  patched
;
;     11daf  36f19 mov esi, [clock]             a73e8h    32e6ch
;     11dbf  36f4c cmp esi, [clock]             a73e8h    32e6ch
;     11dc8  36f54 mov esi, [clock]             a73e8h    32e6ch
;     11dd1  36f5a mov eax, [clock]             a73e8h    32e6ch
;     12b22  37005 mov esi, [clock]             a73e8h    32e6ch
;     12b46  37029 mov esi, [clock]             a73e8h    32e6ch
;     4b762  36f61 cmp eax, 708h                708h      384h

        org     100h

        mov     ax, 3d01h               ; open for writing
        mov     dx, exe
        int     21h
        jc      done
        mov     bx, ax                  ; file handle
        mov     si, offsets
next:   mov     ax, 4200h               ; move to the target offset
        xor     cx, cx
        mov     dx, [si]
        inc     cx
        int     21h
        mov     ah, 40h                 ; replace it
        mov     cx, 4
        mov     dx, target
        int     21h
        add     si, 2
        cmp     si, offsets.end
        jb      next
        mov     ax, 4200h               ; move to the timeout
        mov     cx, 4
        mov     dx, 0b762h
        int     21h
        mov     ah, 40h                 ; halve it
        mov     cx, 2
        mov     dx, timeout
        int     21h
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

exe:    db      "SLAM.EXE", 0
target: dd      0a2e6ch - 70000h
timeout:
        dw      384h
offsets:
        dw      1dafh, 1dbfh, 1dc8h, 1dd1h, 2b22h, 2b46h
.end:
