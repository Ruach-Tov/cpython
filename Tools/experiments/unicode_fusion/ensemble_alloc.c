/* Disposable single-thread GIL process only. Wrap existing allocators for
   one callback and restore them even if the callback raises. */
#include <Python.h>

typedef struct {
    PyMemAllocatorEx base;
    unsigned long long calls, bytes;
} Meter;

static void *
count_alloc(void *ctx, size_t n)
{
    Meter *m = ctx;
    m->calls++;
    m->bytes += n;
    return m->base.malloc(m->base.ctx, n);
}

static void *
count_zero(void *ctx, size_t n, size_t size)
{
    Meter *m = ctx;
    m->calls++;
    m->bytes += n * size;
    return m->base.calloc(m->base.ctx, n, size);
}

static void *
count_resize(void *ctx, void *ptr, size_t n)
{
    Meter *m = ctx;
    m->calls++;
    m->bytes += n;
    return m->base.realloc(m->base.ctx, ptr, n);
}

static void
pass_free(void *ctx, void *ptr)
{
    Meter *m = ctx;
    m->base.free(m->base.ctx, ptr);
}

static PyObject *
measure(PyObject *self, PyObject *callable)
{
    PyMemAllocatorDomain domains[] = {PYMEM_DOMAIN_MEM, PYMEM_DOMAIN_OBJ};
    Meter counters[2] = {0};
    for (int i = 0; i < 2; i++) {
        PyMem_GetAllocator(domains[i], &counters[i].base);
        PyMemAllocatorEx wrapper = {
            &counters[i], count_alloc, count_zero, count_resize, pass_free
        };
        PyMem_SetAllocator(domains[i], &wrapper);
    }
    PyObject *result = PyObject_CallNoArgs(callable);
    for (int i = 1; i >= 0; i--) {
        PyMem_SetAllocator(domains[i], &counters[i].base);
    }
    if (!result) return NULL;
    return Py_BuildValue("NKK", result, counters[0].calls + counters[1].calls,
                         counters[0].bytes + counters[1].bytes);
}

static PyMethodDef methods[] = {
    {"measure", measure, METH_O, NULL},
    {NULL}
};
static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_requests", NULL, -1, methods
};
PyMODINIT_FUNC PyInit__requests(void) { return PyModule_Create(&module); }
