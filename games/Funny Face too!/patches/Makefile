all: register.com
%.com: %.asm
	nasm -f bin -o $@ $<
clean:
	$(RM) register.com
