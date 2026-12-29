all: autoplay.com flipfix.com
%.com: %.asm
	nasm -f bin -o $@ $<
clean:
	$(RM) autoplay.com flipfix.com
