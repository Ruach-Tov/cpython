"""Derive diagnostic controls from the release. Only fast is a candidate."""
from pathlib import Path
import os
import subprocess

tree = Path(os.environ['W']).parent
original = Path('../formats.c').read_text()
fast = original.replace('start(Target *t, PyObject *args)', 'start(Target *t, PyObject *const *args, Py_ssize_t nargs)')
start = fast.index('    PyObject *tag, *attrs;')
end = fast.index('    t->depth++;', start)
fast = fast[:start]+'''    if (nargs != 2 || !PyUnicode_Check(args[0]) || !PyDict_Check(args[1])) {
        PyErr_SetString(PyExc_TypeError, "expected a tag and attribute dictionary");
        return NULL;
    }
    PyObject *tag = args[0], *attrs = args[1];
'''+fast[end:]
fast = fast.replace('(PyCFunction)start, METH_VARARGS', '_PyCFunction_CAST(start), METH_FASTCALL')
variants = dict(fast=fast)
for label, enabled in [('empty', ()), ('start', ('start',)), ('end', ('end',)),
                       ('data', ('data',)), ('events', ('start','end','data')),
                       ('unpack', ('start','end','data'))]:
    s = original
    for callback in ('start', 'end', 'data'):
        if callback not in enabled:
            s = ''.join(line for line in s.splitlines(True)
                        if not line.startswith('    {"'+callback+'"'))
        pos = s.index('{\n',s.index('\n'+callback+'(Target'))+2
        if callback == 'start' and label == 'unpack':
            pos = s.index('    t->depth++;',pos)
        s = s[:pos]+'    Py_RETURN_NONE;\n'+s[pos:]
    variants[label] = s
variants['no_math'] = original.replace(
    '!weave_row(&t->program, t->value[0], t->value[1], &t->total)', '0')
for label, src in variants.items():
    directory = Path(label)
    directory.mkdir(exist_ok=True)
    path = directory/'formats.c'
    path.write_text(src)
    subprocess.run(['cc','-O2','-fPIC','-Wall','-Werror','-Wno-unused-function',
                    '-shared','-I..','-I'+str(tree),'-I'+str(tree/'Include'),str(path),
                    '-o',str(directory/'_weave_formats.so')],check=True)
