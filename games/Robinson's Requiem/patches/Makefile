all: noflags.com voicefix.com
%.com: %.asm
	nasm -f bin -o $@ $<
clean:
	$(RM) noflags.com voicefix.com
