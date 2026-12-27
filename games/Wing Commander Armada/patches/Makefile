export INCLUDE := $(WATCOM)/h
export PATH := $(PATH):$(WATCOM)/binl

armada/unpack.exe: unpack.c
	wcl -q -bt=dos -ms -3 -ox -k4096 -fe=$@ $<
	$(RM) unpack.o
clean:
	$(RM) armada/unpack.exe
