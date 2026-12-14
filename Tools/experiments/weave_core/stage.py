"""Join the existing scanner, writer and event target in a private build."""
from pathlib import Path
import sys

src = Path(sys.argv[1]).read_text()
def edit(old, new):
    global src
    assert src.count(old) == 1, old
    src = src.replace(old, new)

edit('#include <Python.h>', '#include "scanner.c"')
edit('#include "machine.h"', '#include "sink.h"')
edit('    Row row;', '    Row row;\n    Sink sink;')
edit('if (!t->failed && !reduce_row(&t->row)) t->failed = 1;', '''if (!t->failed) {
                int rc = accept(&t->sink, &t->row);
                if (rc <= 0) t->failed = 1;
                if (rc < 0) return -1;
            }''')
edit('return finish_row_sums(&t->row);', '''t->failed = 1;  /* single-use target */
    return finish(&t->sink, &t->row);''')
edit('    Py_DECREF(t->owner);', '    discard(&t->sink);\n    Py_DECREF(t->owner);')
edit('    PyObject *owner, *record;', '    PyObject *owner, *record, *spec = Py_None;')
edit('"OOI", &owner, &record, &attributes', '"OOI|O", &owner, &record, &attributes, &spec')
edit('    t->row.p = p;', '''    t->row.p = p;
    if (bind_sink(&t->sink, p, spec) < 0) {
        Py_DECREF(t);
        return NULL;
    }''')
edit('static PyMethodDef methods[] = {', '''static PyMethodDef methods[] = {
    {"records", records, METH_VARARGS, NULL},''')
edit('#include "csv_rows.h"', '#define decimal sum_decimal\n#include "csv_rows.h"\n#undef decimal')

# A CHECK prefix carries validation-only dependencies. The compiled demand
# mask retains them, and the arithmetic interpreter starts after the prefix.
edit('        if (op == W_LOAD) {', '''        if (op == W_CHECK) {
            if (arg >= DEMAND_SLOTS || p->outputs || depth) return 0;
            used |= BIT(arg);
            p->operands[0] |= BIT(arg);
            p->start[0] = (uint16_t)(i + 2);
        }
        else if (op == W_LOAD) {''')
Path(sys.argv[2]).write_text(src)
