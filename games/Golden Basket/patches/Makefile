all: hissfix.com
%.com: %.asm
	nasm -f bin -o $@ $<
clean:
	$(RM) hissfix.com
