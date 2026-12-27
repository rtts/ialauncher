#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define PARTS 6
#define HEADER 0x80
#define ENTRY 25
#define WINDOW 16384
#define END 519

typedef unsigned char Byte;

typedef struct {
    unsigned long offset, packed, size;
    Byte method;
    char name[13];
} Entry;

typedef struct {
    Byte symbol[256], length[256];
} Table;

static const Byte length_bits[16] = {
    2, 3, 3, 3, 4, 4, 4, 5, 5, 5, 5, 6, 6, 6, 7, 7
};
static const Byte distance_bits[64] = {
    2, 4, 4, 5, 5, 5, 5, 6, 6, 6, 6, 6, 6, 6, 6, 6,
    6, 6, 6, 6, 6, 6, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7,
    7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7,
    8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8
};
static const unsigned short base[16] = {
    3, 2, 4, 5, 6, 7, 8, 9, 10, 12, 16, 24, 40, 72, 136, 264
};
static const Byte extra[16] = {
    0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8
};

static Table lengths, distances;
static Byte input[WINDOW], output[WINDOW];
static unsigned input_pos, input_size;
static unsigned long bit_buffer;
static unsigned bit_count;
static FILE *part;
static int part_number;

static void fail(const char *message)
{
    printf("\n%s\n", message);
    exit(1);
}

static void open_part(int number)
{
    char name[13];

    if (part)
        fclose(part);
    sprintf(name, "main.%03d", number);
    part = fopen(name, "rb");
    if (!part)
        fail("Can't open the archive");
    setvbuf(part, NULL, _IONBF, 0);
    part_number = number;
}

static void seek_archive(unsigned long offset)
{
    unsigned long size;
    int number;

    for (number = 1; number <= PARTS; number++) {
        open_part(number);
        fseek(part, 0, SEEK_END);
        size = ftell(part);
        if (offset < size) {
            fseek(part, offset, SEEK_SET);
            input_pos = input_size = 0;
            bit_buffer = 0;
            bit_count = 0;
            return;
        }
        offset -= size;
    }
    fail("The archive is incomplete");
}

static void refill(void)
{
    input_pos = 0;
    while ((input_size = fread(input, 1, WINDOW, part)) == 0) {
        if (part_number == PARTS)
            fail("The archive is incomplete");
        open_part(part_number + 1);
    }
}

static Byte next_byte(void)
{
    if (input_pos == input_size)
        refill();
    return input[input_pos++];
}

#define NEED(n) \
    while (bit_count < (n)) { \
        bit_buffer |= (unsigned long)next_byte() << bit_count; \
        bit_count += 8; \
    }
#define DROP(n) (bit_buffer >>= (n), bit_count -= (n))

static void build(Table *table, const Byte *bits, int count)
{
    unsigned code = 0, reversed, i;
    int length, symbol, bit;

    for (length = 1; length <= 8; length++) {
        code <<= 1;
        for (symbol = 0; symbol < count; symbol++) {
            if (bits[symbol] != length)
                continue;
            reversed = 0;
            for (bit = 0; bit < length; bit++)
                if (!(code >> bit & 1))
                    reversed |= 1 << (length - 1 - bit);
            for (i = reversed; i < 256; i += 1 << length) {
                table->symbol[i] = symbol;
                table->length[i] = length;
            }
            code++;
        }
    }
}

static void write_output(FILE *file, unsigned size)
{
    if (fwrite(output, 1, size, file) != size)
        fail("The disk is full");
}

static void explode(FILE *file, unsigned long size)
{
    unsigned long total = 0;
    unsigned pos = 0, length, distance, from, code, shift;
    unsigned dictionary;

    if (next_byte() != 0)
        fail("Unknown compression method");
    dictionary = next_byte();
    if (dictionary < 4 || dictionary > 6)
        fail("Unknown compression method");
    for (;;) {
        NEED(16);
        if (!(bit_buffer & 1)) {
            output[pos++] = (Byte)(bit_buffer >> 1);
            DROP(9);
            total++;
            if (pos == WINDOW) {
                write_output(file, WINDOW);
                pos = 0;
            }
            continue;
        }
        DROP(1);
        code = (unsigned)bit_buffer & 255;
        DROP(lengths.length[code]);
        code = lengths.symbol[code];
        length = base[code];
        if (extra[code]) {
            NEED(8);
            length += (unsigned)bit_buffer & ((1 << extra[code]) - 1);
            DROP(extra[code]);
        }
        if (length == END)
            break;
        NEED(16);
        shift = length == 2 ? 2 : dictionary;
        code = (unsigned)bit_buffer & 255;
        DROP(distances.length[code]);
        distance = distances.symbol[code] << shift;
        distance += ((unsigned)bit_buffer & ((1 << shift) - 1)) + 1;
        DROP(shift);
        if (distance > total)
            fail("The archive is damaged");
        total += length;
        from = (pos - distance) & (WINDOW - 1);
        if (pos + length < WINDOW && from + length < WINDOW) {
            do
                output[pos++] = output[from++];
            while (--length);
            continue;
        }
        do {
            output[pos++] = output[from++];
            from &= WINDOW - 1;
            if (pos == WINDOW) {
                write_output(file, WINDOW);
                pos = 0;
            }
        } while (--length);
    }
    write_output(file, pos);
    if (total != size)
        fail("The archive is damaged");
}

static unsigned long read_long(void)
{
    unsigned long value = next_byte();

    value |= (unsigned long)next_byte() << 8;
    value |= (unsigned long)next_byte() << 16;
    value |= (unsigned long)next_byte() << 24;
    return value;
}

int main(void)
{
    static Entry entries[32];
    Entry *entry;
    FILE *file;
    int count, i, j;

    build(&lengths, length_bits, 16);
    build(&distances, distance_bits, 64);
    seek_archive(0x54);
    count = next_byte();
    if (count > 32)
        fail("Unknown archive");
    seek_archive(HEADER);
    for (i = 0; i < count; i++) {
        entry = &entries[i];
        entry->offset = read_long();
        entry->packed = read_long();
        entry->size = read_long();
        entry->method = next_byte();
        for (j = 0; j < ENTRY - 13; j++)
            entry->name[j] = next_byte();
    }
    while (count--) {
        entry = &entries[count];
        if (strcmp(entry->name, "ARMADA.EXE") == 0)
            continue;
        if (entry->method != 1)
            fail("Unknown compression method");
        printf("Unpacking %s...\n", entry->name);
        file = fopen(entry->name, "wb");
        if (!file)
            fail("Can't create the file");
        setvbuf(file, NULL, _IONBF, 0);
        seek_archive(entry->offset);
        explode(file, entry->size);
        if (fclose(file) != 0)
            fail("The disk is full");
    }
    return 0;
}
