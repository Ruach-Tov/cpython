#include "weave.h"

static int
bind_program(WeaveProgram *p, PyObject *wire)
{
    if (!PyBytes_CheckExact(wire) ||
        !weave_compile(p, (const uint8_t *)PyBytes_AS_STRING(wire),
                       PyBytes_GET_SIZE(wire))) {
        PyErr_SetString(PyExc_ValueError, "invalid Weave row program");
        return 0;
    }
    return 1;
}
