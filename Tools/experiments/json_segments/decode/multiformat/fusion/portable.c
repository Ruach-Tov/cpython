/* Compile the existing demand compiler and CSV reader with installed Python
   headers. No dependency on NumPy headers or interpreter internals. */
#include "compiler.h"
#include "matrix.h"
#include "csv_matrix.h"

static PyMethodDef methods[] = {
    {"compile", compile_plan, METH_VARARGS, NULL},
    {"_csv_matrix", csv_matrix, METH_VARARGS, NULL},
    {NULL}
};
static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_unified", NULL, -1, methods
};
PyMODINIT_FUNC PyInit__unified(void) { return PyModule_Create(&module); }
