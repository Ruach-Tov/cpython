/* Private to one scan. The input owns the spans and the memo owns the
   canonical keys. Both outlive every use, including recursive objects. */
#define SLOTS 64
#define MAX_KEY 64
typedef struct {
    PyObject *key;
    const void *span;
} Candidate;

#if KEY_MODE == 3
typedef struct {
    Py_UCS4 ch;
    uint16_t child, sibling;
    PyObject *terminal;
} Node;
typedef struct {
    Node nodes[512];  /* zero is the root and the null link */
    unsigned used;
} KeyTable;
#else
typedef struct {
#if KEY_MODE >= 5
    Candidate predicted[SLOTS];
    /* Parallel arrays keep the candidate spans naturally aligned. */
    unsigned char predicted_action[SLOTS];
    unsigned char slot_action[256];
#if KEY_MODE == 6
    size_t misses;
#endif
#endif
    Candidate slots[KEY_MODE >= 4 ? 256 : SLOTS];
} KeyTable;
#endif

typedef struct {
    PyObject *dict;
    KeyTable *table;
    int attempted;
} KeyMemo;

static inline KeyTable *
key_table(KeyMemo *memo, Py_ssize_t length)
{
    if (!memo->attempted && length >= 256) {
        memo->attempted = 1;
        memo->table = PyMem_Calloc(1, sizeof(KeyTable));
        /* Allocation failure simply disables recognition. */
    }
#if KEY_MODE == 6
    /* Stop at an object boundary. Ancestor frames can still score hits. */
    if (memo->table && memo->table->misses >= 128) {
        return NULL;
    }
#endif
    return memo->table;
}

#if KEY_MODE >= 4
/* Sample the ends. A collision only costs a miss or a comparison. */
static inline size_t
bucket(int kind, const void *span, Py_ssize_t n)
{
    uint32_t h = (uint32_t)n;
    if (n >= 2) {
        h = h * 31 + PyUnicode_READ(kind, span, 0);
        h = h * 31 + PyUnicode_READ(kind, span, 1);
        h = h * 31 + PyUnicode_READ(kind, span, n - 2);
        h = h * 31 + PyUnicode_READ(kind, span, n - 1);
    }
    return (h * 2654435761U) >> 24;
}
#endif

#if KEY_MODE != 3
static inline int
matches(Candidate c, int kind, const void *span, Py_ssize_t available)
{
    if (!c.key) {
        return 0;
    }
    Py_ssize_t n = PyUnicode_GET_LENGTH(c.key);
    return n < available && PyUnicode_READ(kind, span, n) == '"' &&
           !memcmp(span, c.span, (size_t)n * kind);
}
#endif

static inline PyObject *
recognize(KeyTable *table, size_t pos, int kind, const void *span,
          Py_ssize_t available)
{
#if KEY_MODE == 3
    Node *node = table->nodes;
    for (Py_ssize_t i = 0; i < available && i <= MAX_KEY; i++) {
        Py_UCS4 ch = PyUnicode_READ(kind, span, i);
        if (ch == '"') {
            return node->terminal;
        }
        unsigned j = node->child;
        while (j && table->nodes[j].ch != ch) {
            j = table->nodes[j].sibling;
        }
        if (!j) {
            break;
        }
        node = &table->nodes[j];
    }
#else
#if KEY_MODE >= 4
#if KEY_MODE >= 5
    size_t ordinal = pos;
    Candidate *prediction = &table->predicted[pos];
    if (matches(*prediction, kind, span, available)) {
#if KEY_MODE == 6
        table->misses = 0;
#endif
        return prediction->key;
    }
#endif
    Py_ssize_t limit = Py_MIN(available, MAX_KEY + 1);
    Py_ssize_t length = 0;
    if (kind == PyUnicode_1BYTE_KIND) {
        const char *quote = memchr(span, '"', limit);
        if (!quote) {
            return NULL;
        }
        length = quote - (const char *)span;
    }
    else {
        while (length < limit && PyUnicode_READ(kind, span, length) != '"') {
            length++;
        }
        if (length == limit) {
            return NULL;
        }
    }
    pos = bucket(kind, span, length);
#endif
    const unsigned probes = KEY_MODE == 1 ? 1 : 4;
    for (unsigned i = 0; i < probes; i++) {
        Candidate c = table->slots[(pos + i) % Py_ARRAY_LENGTH(table->slots)];
        if (matches(c, kind, span, available)) {
#if KEY_MODE >= 5
            *prediction = c;
            table->predicted_action[ordinal] = table->slot_action[(pos + i) % 256];
#if KEY_MODE == 6
            table->misses = 0;
#endif
#endif
            return c.key;
        }
    }
#endif
    return NULL;
}

static inline void
learn(KeyTable *table, size_t pos, int kind, const void *span,
      Py_ssize_t length, PyObject *key, unsigned char decision)
{
#if KEY_MODE == 6
    table->misses++;
#endif
    /* Every escape consumes more code points than it produces. Only
       raw spellings validated under this scanner's strictness qualify. */
    if (length > MAX_KEY || length != PyUnicode_GET_LENGTH(key)) {
        return;
    }
#if KEY_MODE == 3
    Node *node = table->nodes;
    for (Py_ssize_t i = 0; i < length; i++) {
        Py_UCS4 ch = PyUnicode_READ(kind, span, i);
        uint16_t *link = &node->child;
        while (*link && table->nodes[*link].ch != ch) {
            link = &table->nodes[*link].sibling;
        }
        if (!*link) {
            if (table->used + 1 >= Py_ARRAY_LENGTH(table->nodes)) {
                return;
            }
            *link = ++table->used;
            table->nodes[*link].ch = ch;
        }
        node = &table->nodes[*link];
    }
    node->terminal = key;
#else
#if KEY_MODE >= 5
    table->predicted[pos] = (Candidate){key, span};
    table->predicted_action[pos] = decision;
#endif
#if KEY_MODE >= 4
    pos = bucket(kind, span, length);
    for (unsigned i = 0; i < 3 && table->slots[pos].key; i++) {
        pos = (pos + 1) % Py_ARRAY_LENGTH(table->slots);
    }
#endif
    table->slots[pos] = (Candidate){key, span};
#if KEY_MODE >= 5
    table->slot_action[pos] = decision;
#endif
#endif
}
