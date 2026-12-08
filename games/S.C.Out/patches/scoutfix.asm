; Fix broken intro
;
; SCOUT.EXE plays the intro and then starts GAME.EXE with
;
;     execl("GAME.EXE", "GAME.EXE", NULL);
;
; In DOSBox, the game dies right away with "Abnormal program
; termination", drawn over the last frame of the intro. The bug is in
; the exec code of the Borland C++ 1991 runtime library, which both
; programs are built with. On a real PC it almost never showed, which
; is why it surfaces only now.
;
;
; How Borland's exec works
; ------------------------
;
; As on Unix, exec replaces the running program with the new one. DOS
; has no such call: its exec, function 4B00h, runs the new program as
; a child and returns when it exits. Borland builds exec on top of
; DOS's overlay loader instead, and the new program takes over the
; memory and the PSP of the old one:
;
;     1. shrink the program's memory block to everything DOS can give
;        it, and keep the segment just past its end, the top of
;        memory, in dx
;     2. copy a small loader stub to the last 0x17 paragraphs of the
;        block
;     3. copy the environment, with the new program's path appended
;     4. call _cexit, which puts back the interrupt vectors the
;        runtime took over at startup: INT 0 (divide error), INT 4,
;        INT 5 and INT 6
;     5. jump to the stub, which loads GAME.EXE over the old program
;        with DOS function 4B03h (load overlay), stores dx in the PSP
;        as the top of memory, at offset 2, and jumps to the new
;        program's entry point
;
;
; The bug
; -------
;
; Step 4 overwrites dx. The last thing _cexit does is restore INT 6:
;
;     mov  ax, 2506h
;     lds  dx, [saved INT 6 vector]
;     int  21h
;
; so the top of memory that the stub stores in the PSP is the offset
; of the original INT 6 handler.
;
; The startup code of GAME.EXE takes the PSP at its word. It subtracts
; its stack segment from the top of memory, and if the stack does not
; fit in what is left, it aborts with "Abnormal program termination".
; GAME.EXE is loaded at segment 0x1a3, so its stack segment is 0x1c10.
; With its 4 KB stack, it needs a top of memory of at least 0x1d11.
;
;
; Why it only surfaces now
; ------------------------
;
; On an IBM-compatible BIOS, an unused vector like INT 6 points to a
; dummy iret near the top of the BIOS segment, F000:FF53 on most
; machines. The wrong top of memory is then 0xff53, well above what
; the game needs. The game then shrinks its block to what it uses,
; which works because the block really runs up to 640 KB. The bug did
; no harm, and nobody noticed.
;
; DOSBox points INT 6 at F000:1060, so the top of memory becomes
; 0x1060, which is less than 0x1d11, and the game aborts. It would
; also have failed on a real PC where a memory manager had hooked
; INT 6 at a low offset.
;
; The exit code of the abort, 3, is also the exit code of SCOUT.EXE,
; because GAME.EXE took over its PSP. The batch file only got on with
; the game because "game" was run again after "scout", this time with
; a correct PSP.
;
;
; The fix
; -------
;
; The exec code in SCOUT.EXE, at 0x1834 into the unpacked code, reads:
;
;     original                          patched
;
;     1834 mov  es, [bp-0xc]            1834 mov  es, [bp-0xc]
;          ...                               ...
;     185f push es                      185f push es
;     1860 push ds                      1860 push dx  (1)
;     1861 mov  ds, [cs:0x260]          1861 mov  ds, [cs:0x260]
;     1866 nop                          1866 nop
;     1867 push cs                      1867 push cs
;     1868 call 0x716  ; _cexit         1868 call 0x716  ; _cexit
;     186b pop  ds                      186b pop  dx  (1)
;     186c cmp  byte [cs:0x1661], 0     186c cmp  byte [cs:0x1661], 0
;     1872 jnz  0x187d                  1872 jnz  0x187d
;     1874 mov  es, [cs:0x165f]         1874 mov  es, [cs:0x165f]
;     1879 mov  ah, 49h                 1879 mov  ah, 49h
;     187b int  21h                     187b int  21h
;     187d pop  cx                      187d pop  cx
;     187e jmp  far [cs:0x165b]         187e jmp  far [cs:0x165b]
;
;     (1) ds was saved around the call to _cexit, but nothing reads it
;         afterwards: the code that follows addresses everything
;         through cs and es, and the stub sets its own ds. Saving dx
;         instead keeps the top of memory, and the stub stores the
;         right value in the PSP.
;
; Only two bytes change: 0x1e (push ds) becomes 0x52 (push dx), and
; 0x1f (pop ds) becomes 0x5a (pop dx).
;
; SCOUT.EXE is packed with LZEXE 0.91, which stores each byte either
; as is, as a literal, or as a copy of earlier output. Both bytes
; happen to be literals, at offsets 0x131d and 0x1326 of SCOUT.EXE,
; and no later copy reads them, so changing them in the file changes
; nothing else.
;
; LZEXE keeps a checksum in its header, but the unpacker ignores it.

        org     100h

        mov     ax, 3d01h               ; open for writing
        mov     dx, fname
        int     21h
        jc      done
        xchg    bx, ax                  ; bx = file handle
        mov     dx, 131dh
        mov     si, pushdx
        call    patch
        mov     dx, 1326h
        mov     si, popdx
        call    patch
        mov     ah, 3eh                 ; close
        int     21h
done:   ret

patch:  mov     ax, 4200h               ; seek to dx from the start
        xor     cx, cx
        int     21h
        mov     ah, 40h                 ; write 1 byte from si
        mov     cx, 1
        mov     dx, si
        int     21h
        ret

fname:  db      "SCOUT.EXE", 0
pushdx: push    dx
popdx:  pop     dx
