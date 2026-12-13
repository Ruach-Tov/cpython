/* Three bytes per remaining mask. Use byte offsets, avoiding alignment
   assumptions about the immutable bytes payload of a packed callable. */
enum Action { UNREACHABLE, DONE, BYTE_MATCH, PAIR_MATCH, RANGE_MATCH, PACKED };
enum { HEADER_BYTES = 136, ENTRY_BYTES = 3 };

static inline const unsigned char *
entry_for(const unsigned char *table, unsigned remaining)
{
    return table + HEADER_BYTES + remaining * ENTRY_BYTES;
}

static void
compile_states(unsigned char *table, unsigned active)
{
    /* Characters with identical effects always cause the same transition.
       Group them once. Bounds and counts suffice to detect contiguous sets. */
    struct Event {
        unsigned char bits, first, last, size;
    } events[128];
    unsigned char index[256] = {0};
    int count = 0;
    for (int c = 0; c < 128; c++) {
        unsigned bits = table[c];
        if (!bits) {
            continue;
        }
        if (!index[bits]) {
            events[count] = (struct Event){bits, c, c, 0};
            index[bits] = ++count;
        }
        struct Event *event = &events[index[bits]-1];
        event->last = c;
        event->size++;
    }
    /* Every transition clears bits. Descending order finds the exact
       closure in one pass, including implications involving >2 rules. */
    unsigned char reachable[256] = {0};
    reachable[active] = 1;
    for (int mask = (int)active; mask >= 0; mask--) {
        if (!reachable[mask]) {
            continue;
        }
        int first = 0, last = 0, size = 0, uniform = 1;
        for (int i = 0; i < count; i++) {
            struct Event event = events[i];
            if (!(mask & event.bits)) {
                continue;
            }
            reachable[mask & ~event.bits] = 1;
            if (!size) {
                first = event.first;
            }
            else if ((table[first] ^ event.bits) & mask) {
                uniform = 0;
            }
            last = Py_MAX(last, event.last);
            size += event.size;
        }
        unsigned char *e = table + HEADER_BYTES + mask * ENTRY_BYTES;
        e[0] = size == 0 ? DONE :
               size == 1 ? BYTE_MATCH :
               size == 2 ? PAIR_MATCH :
               uniform && last-first+1 == size ? RANGE_MATCH : PACKED;
        e[1] = first;
        e[2] = last;
    }
}
