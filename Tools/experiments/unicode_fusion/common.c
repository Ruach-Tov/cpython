/* Private GIL-only prototype. Compile with v5's generated sources.
   No calls to Python or GC-tracked allocations between JSON walks. */
#include "splitsinks.c"
#include "runs.h"

enum Opcode { TEXT, SLICES, TABLE, JSON_VALUE, FIXED_UTF8, DENSE_UTF8, ASCII_SLICES };
typedef union {
    Nested unicode;
    u8_Nested utf8;
} JsonPlan;

typedef struct {
    uint16_t op;
    PyObject *source;  /* strong reference, or an owned tuple snapshot */
    Py_ssize_t length;
    union {
        Run *rows;
        JsonPlan *json;
    } state;
} Instruction;

/* Keep v5's two typed leaf tapes and numeric kernels intact. */
static int
plan_json(Instruction *ins, PyEncoderObject *enc, Size *size, int bytes)
{
    JsonPlan *plan = ins->state.json;
    if (!plan) plan = PyMem_Calloc(1, sizeof(*plan));
    ins->state.json = plan;
    if (!plan) {
        PyErr_NoMemory();
        return -1;
    }
    PyObject *value = ins->source;
    int root = (PyList_CheckExact(value) || PyTuple_CheckExact(value))
               ? numeric_kind(value, 1) : 0;
    if (bytes) {
        u8_Nested *p = &plan->utf8;
        p->enc = enc;
        p->capacity = 128;
        p->ops = p->local;
        p->w.plan_first = 1;
        p->kind = 1;
        p->root_run = root;
        if (!u8_np_visit(p, value, 0)) return 0;
        return reserve(size, p->total) < 0 ? -1 : 1;
    }
    Nested *p = &plan->unicode;
    p->enc = enc;
    p->capacity = 128;
    p->ops = p->local;
    p->w.plan_first = 1;
    p->maxchar = 127;
    p->root_run = root;
    if (!np_visit(p, value, 0)) return 0;
    size->maximum = Py_MAX(size->maximum, p->maxchar);
    return reserve(size, p->total) < 0 ? -1 : 1;
}

static void
release_json(JsonPlan *plan, int bytes, JsonPlan *local)
{
    if (!plan) return;
    if (bytes) {
        u8_Nested *p = &plan->utf8;
        if (p->ops != p->local) PyMem_Free(p->ops);
        PyMem_Free(p->numbers);
        PyMem_Free(p->w.arena);
    }
    else {
        Nested *p = &plan->unicode;
        if (p->ops != p->local) PyMem_Free(p->ops);
        PyMem_Free(p->numbers);
        PyMem_Free(p->w.arena);
    }
    if (plan != local) PyMem_Free(plan);
}

static int
write_json(Instruction *ins, PyObject *result, Output *out)
{
    if (out->bytes) {
        u8_Nested *p = &ins->state.json->utf8;
        p->out = result;
        p->data = out->data;
        p->pos = out->at;
        u8_np_emit(p, ins->source);
        out->at = p->pos;
        return p->index == p->count && p->cursor == p->used;
    }
    Nested *p = &ins->state.json->unicode;
    p->out = result;
    p->kind = out->kind;
    p->data = out->data;
    p->pos = out->at;
    np_emit(p, ins->source);
    out->at = p->pos;
    return p->index == p->count && p->cursor == p->used;
}

/* No escaping for raw slices. A full supplementary block has a fixed
   64-byte output. Handle mixed blocks and short tails scalar, including NUL. */
static VEC Py_ssize_t
dense_utf8(PyObject *src, unsigned char *dst)
{
    const Py_UCS4 *s = PyUnicode_4BYTE_DATA(src)+1;
    Py_ssize_t n = PyUnicode_GET_LENGTH(src)-2;
    Py_ssize_t i = 0, pos = 0;
    while (i < n) {
        if (n-i >= 16) {
            __m512i x = _mm512_loadu_si512(s+i);
            if (!_mm512_cmplt_epu32_mask(x, _mm512_set1_epi32(65536))) {
                if (dst) {
                    __m512i a = _mm512_srli_epi32(x,18);
                    __m512i b = _mm512_and_si512(_mm512_srli_epi32(x,4),_mm512_set1_epi32(0x3f00));
                    __m512i c = _mm512_and_si512(_mm512_slli_epi32(x,10),_mm512_set1_epi32(0x3f0000));
                    __m512i d = _mm512_slli_epi32(_mm512_and_si512(x,_mm512_set1_epi32(63)),24);
                    __m512i pair = _mm512_or_si512(_mm512_or_si512(a,b),_mm512_or_si512(c,d));
                    _mm512_storeu_si512(dst+pos,_mm512_or_si512(pair,_mm512_set1_epi32(0x808080f0)));
                }
                pos += 64;
                i += 16;
                continue;
            }
        }
        Py_UCS4 ch = s[i++];
        if (Py_UNICODE_IS_SURROGATE(ch)) return -1;
        if (dst) {
            Output out = {dst, 1, 1, pos};
            Run r = {.text=src,.start=i,.length=1};
            emit(&out,&r,0);
            pos = out.at;
        }
        else pos += 1 + (ch >= 128) + (ch >= 2048) + (ch >= 65536);
    }
    return pos;
}

/* One dispatch per batch, independent of the number of rows or leaves. */
static int
prepare(Instruction *ins, Size *size, int bytes, PyEncoderObject *enc)
{
    PyObject *src = ins->source;
    switch (ins->op) {
    case TEXT: {
        if (!PyUnicode_CheckExact(src)) return 0;
        Run r = {.text=src, .length=PyUnicode_GET_LENGTH(src)};
        return measure(size, &r, 0, bytes) < 0 ? -1 : 1;
    }
    case SLICES:
        /* A regular ASCII batch needs neither per-field descriptors nor
           widening decisions in the common case. Commit only after proof. */
        if (PyTuple_GET_SIZE(src)) {
            PyObject *first = PyTuple_GET_ITEM(src, 0);
            if (PyUnicode_CheckExact(first) && PyUnicode_IS_ASCII(first) &&
                PyUnicode_GET_LENGTH(first) <= 256) {
                Size trial = *size;
                Py_ssize_t i;
                for (i = 0; i < PyTuple_GET_SIZE(src); i++) {
                    PyObject *s = PyTuple_GET_ITEM(src, i);
                    if (!PyUnicode_CheckExact(s) || !PyUnicode_IS_ASCII(s)) break;
                    if (reserve(&trial, Py_MAX(0,PyUnicode_GET_LENGTH(s)-2)) < 0) return -1;
                }
                if (i == PyTuple_GET_SIZE(src)) {
                    ins->op = ASCII_SLICES;
                    *size = trial;
                    return 1;
                }
            }
        }
        if (bytes && PyTuple_GET_SIZE(src)) {
            PyObject *first = PyTuple_GET_ITEM(src,0);
            if (!PyUnicode_CheckExact(first) || PyUnicode_KIND(first) != 4 ||
                PyUnicode_GET_LENGTH(first) < 18) {
                return plan_rows(src, NULL, 0, bytes, size);
            }
            int fixed = fixed_size(src, size);
            if (fixed < 0) return -1;
            if (fixed) {
                ins->op = FIXED_UTF8;
                return 1;
            }
            Size trial = *size;
            for (Py_ssize_t i=0; i<PyTuple_GET_SIZE(src); i++) {
                PyObject *s = PyTuple_GET_ITEM(src,i);
                if (!PyUnicode_CheckExact(s) || PyUnicode_KIND(s) != 4 ||
                    PyUnicode_GET_LENGTH(s) < 18 || PyUnicode_GET_LENGTH(s) > PY_SSIZE_T_MAX/4) {
                    return plan_rows(src, NULL, 0, bytes, size);
                }
                Py_ssize_t n = dense_utf8(s,NULL);
                if (n < 0) return 0;
                if (reserve(&trial,n) < 0) return -1;
            }
            *size = trial;
            ins->op = DENSE_UTF8;
            return 1;
        }
        return plan_rows(src, NULL, 0, bytes, size);
    case TABLE: {
        Py_ssize_t n = PyTuple_GET_SIZE(src);
        if (n && !ins->state.rows) {
            ins->state.rows = PyMem_Calloc(n, sizeof(Run));
            if (!ins->state.rows) {
                PyErr_NoMemory();
                return -1;
            }
        }
        return plan_rows(src, ins->state.rows, 1, bytes, size);
    }
    case JSON_VALUE:
        return plan_json(ins, enc, size, bytes);
    default:
        return 0;
    }
}

static int
write_instruction(Instruction *ins, PyObject *result, Output *out)
{
    PyObject *src = ins->source;
    switch (ins->op) {
    case TEXT: {
        Run r = {.text=src, .length=PyUnicode_GET_LENGTH(src)};
        if (r.length) emit(out, &r, 0);
        return 1;
    }
    case ASCII_SLICES:
        if (out->kind == 1) {
            for (Py_ssize_t i=0; i<PyTuple_GET_SIZE(src); i++) {
                PyObject *s = PyTuple_GET_ITEM(src,i);
                Py_ssize_t n = PyUnicode_GET_LENGTH(s)-2;
                if (n > 0) {
                    memcpy((char *)out->data+out->at, PyUnicode_1BYTE_DATA(s)+1, n);
                    out->at += n;
                }
            }
            return 1;
        }
        /* A later producer widened the whole destination. */
        /* fall through */
    case SLICES:
    case TABLE:
        return write_rows(src, ins->state.rows, ins->op == TABLE, result, out) == 0;
    case DENSE_UTF8:
        for (Py_ssize_t i=0; i<PyTuple_GET_SIZE(src); i++) {
            Py_ssize_t n = dense_utf8(PyTuple_GET_ITEM(src,i),(unsigned char *)out->data+out->at);
            if (n < 0) return 0;
            out->at += n;
        }
        return 1;
    case FIXED_UTF8:
        fixed_write(src, (unsigned char *)out->data + out->at);
        out->at += ins->length;
        return 1;
    case JSON_VALUE:
        return write_json(ins, result, out);
    }
    return 0;
}

static PyObject *
compose(PyObject *mod, PyObject *args)
{
    PyObject *program, *result = NULL;
    int bytes;
    if (!PyArg_ParseTuple(args, "O!p", &PyTuple_Type, &program, &bytes)) return NULL;
    Py_ssize_t n = PyTuple_GET_SIZE(program);
    Instruction local[8] = {0};
    Run small[16];
    int used_small = 0;
    JsonPlan first;
    Instruction *code = n <= 8 ? local : PyMem_Calloc(n, sizeof(*code));
    if (!code) return PyErr_NoMemory();
    PyEncoderObject enc = {.allow_nan=1};
    Size size = {0,127,0};
    /* Finish all potentially GC-triggering snapshots before planning. */
    for (Py_ssize_t i = 0; i < n; i++) {
        PyObject *pair = PyTuple_GET_ITEM(program, i);
        if (!PyTuple_CheckExact(pair) || PyTuple_GET_SIZE(pair) != 2 ||
            !PyLong_CheckExact(PyTuple_GET_ITEM(pair, 0))) goto unsupported;
        long op = PyLong_AsLong(PyTuple_GET_ITEM(pair, 0));
        if (op < TEXT || op > JSON_VALUE) goto unsupported;
        PyObject *src = PyTuple_GET_ITEM(pair, 1);
        code[i].op = (uint16_t)op;
        if (op == TABLE || op == SLICES) {
            if (!PyTuple_CheckExact(src) && !PyList_CheckExact(src)) goto unsupported;
            code[i].source = PyTuple_CheckExact(src) ? Py_NewRef(src) : PyList_AsTuple(src);
            if (!code[i].source) goto done;
            if (op == TABLE && !used_small && PyTuple_GET_SIZE(code[i].source) <= 16) {
                code[i].state.rows = small;
                used_small = 1;
            }
        }
        else {
            code[i].source = Py_NewRef(src);
            if (op == JSON_VALUE && !enc.item_separator) {
                memset(&first, 0, sizeof(first));
                code[i].state.json = &first;
                enc.item_separator = PyUnicode_FromString(", ");
                enc.key_separator = PyUnicode_FromString(": ");
                if (!enc.item_separator || !enc.key_separator) goto done;
            }
        }
    }
    for (Py_ssize_t i = 0; i < n; i++) {
        Py_ssize_t before = size.size;
        if (prepare(&code[i], &size, bytes, &enc) <= 0 || size.surrogate) goto unsupported;
        code[i].length = size.size - before;
    }
    result = bytes ? PyBytes_FromStringAndSize(NULL, size.size)
                   : PyUnicode_New(size.size, size.maximum);
    if (!result) goto done;
    Output out = {bytes ? (void *)PyBytes_AS_STRING(result) : PyUnicode_DATA(result),
                  bytes ? 1 : PyUnicode_KIND(result), bytes, 0};
    for (Py_ssize_t i = 0; i < n; i++) {
        Py_ssize_t end = out.at + code[i].length;
        if (!write_instruction(&code[i], result, &out) || out.at != end) {
            Py_CLEAR(result);
            if (!PyErr_Occurred()) PyErr_SetString(PyExc_SystemError, "instruction size mismatch");
            goto done;
        }
    }
    goto done;
unsupported:
    if (!PyErr_Occurred()) result = Py_NewRef(Py_None);
done:
    for (Py_ssize_t i = 0; i < n; i++) {
        if (code[i].op == TABLE && code[i].state.rows != small) PyMem_Free(code[i].state.rows);
        if (code[i].op == JSON_VALUE) release_json(code[i].state.json, bytes, &first);
        Py_XDECREF(code[i].source);
    }
    Py_XDECREF(enc.item_separator);
    Py_XDECREF(enc.key_separator);
    if (code != local) PyMem_Free(code);
    return result;
}

static PyMethodDef common_methods[] = {
    {"compose", compose, METH_VARARGS, NULL},
    {NULL, NULL, 0, NULL}
};
static struct PyModuleDef common_module = {
    PyModuleDef_HEAD_INIT, "_common", NULL, -1, common_methods
};
PyMODINIT_FUNC PyInit__common(void) { return PyModule_Create(&common_module); }
