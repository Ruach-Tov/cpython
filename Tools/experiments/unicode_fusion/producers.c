#include "builder.h"

/* An example native caller compiled separately from the builder. */
#define APPEND(call) do { int rc = (call); if (rc != 1) return rc; } while (0)

static int
heading(FusionBuilder *b, PyObject *fields)
{
    APPEND(FUSION_LITERAL(b, "A:"));
    APPEND(fusion_append(b, SLICES, fields));
    return FUSION_LITERAL(b, "\n");
}

static int
body(FusionBuilder *b, PyObject *items, PyObject *document)
{
    APPEND(fusion_append(b, TABLE, items));
    APPEND(FUSION_LITERAL(b, "\n"));
    return fusion_append(b, JSON_VALUE, document);
}

typedef struct {
    PyObject *fields, *items, *doc;
} Page;

static int
append_page(FusionBuilder *b, void *ctx)
{
    Page *page = ctx;
    APPEND(heading(b, page->fields));
    return body(b, page->items, page->doc);
}

PyObject *
fusion_page(PyObject *module, PyObject *const *args, Py_ssize_t n)
{
    if (n != 4 || !PyBool_Check(args[0])) {
        PyErr_SetString(PyExc_TypeError, "page(utf8, fields, items, document)");
        return NULL;
    }
    Page page = {args[1], args[2], args[3]};
    return fusion_build(PyModule_GetState(module), args[0] == Py_True, append_page, &page);
}

typedef struct {
    const char *ops;
    PyObject *const *values;
    Py_ssize_t count;
} Inputs;

static int
append_inputs(FusionBuilder *b, void *ctx)
{
    Inputs *in = ctx;
    for (Py_ssize_t i = 0; i < in->count; i++) {
        FusionOp op;
        switch (in->ops[i]) {
            case 't': op = TEXT; break;
            case 's': op = SLICES; break;
            case 'h': op = TABLE; break;
            case 'j': op = JSON_VALUE; break;
            default:
                PyErr_Format(PyExc_ValueError, "bad operation at index %zd", i);
                return -1;
        }
        APPEND(fusion_append(b, op, in->values[i]));
    }
    return 1;
}

PyObject *
fusion_native(PyObject *module, PyObject *const *args, Py_ssize_t n)
{
    if (n < 2 || !PyBool_Check(args[0]) || !PyBytes_CheckExact(args[1]) ||
        PyBytes_GET_SIZE(args[1]) != n-2) {
        PyErr_SetString(PyExc_TypeError, "native(utf8, opcode_bytes, one input per opcode)");
        return NULL;
    }
    Inputs in = {PyBytes_AS_STRING(args[1]), args+2, n-2};
    return fusion_build(PyModule_GetState(module), args[0] == Py_True, append_inputs, &in);
}
