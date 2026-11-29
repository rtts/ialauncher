all: ssdemo.com vsync.com
ssdemo.com: ssdemo.asm
	nasm -f bin -o $@ $<
vsync.com: vsync.asm
	nasm -f bin -o $@ $<
clean:
	$(RM) ssdemo.com vsync.com
