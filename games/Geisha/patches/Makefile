all: skipcode.com
%.com: %.asm
	nasm -f bin -o $@ $<
clean:
	$(RM) skipcode.com
