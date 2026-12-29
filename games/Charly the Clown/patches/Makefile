all: soundfix.com
%.com: %.asm
	nasm -f bin -o $@ $<
clean:
	$(RM) soundfix.com
