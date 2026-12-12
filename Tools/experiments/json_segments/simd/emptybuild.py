"""Build a per-interpreter pair of immutable results for exact empty roots."""
import sys,sysconfig,subprocess
from pathlib import Path
s=Path('numeric.c').read_text()
def replace(old,new):
    global s
    assert s.count(old)==1,old
    s=s.replace(old,new)
key='static PyObject *\nencoder_call('
replace(key,'''typedef struct {
    PyObject *empty_dict;
    PyObject *empty_array;
} EmptyResults;

static int
empty_clear(PyObject *module)
{
    EmptyResults *r = PyModule_GetState(module);
    Py_CLEAR(r->empty_dict);
    Py_CLEAR(r->empty_array);
    return 0;
}

static int
empty_visit(PyObject *module, visitproc visit, void *arg)
{
    EmptyResults *r = PyModule_GetState(module);
    Py_VISIT(r->empty_dict);
    Py_VISIT(r->empty_array);
    return 0;
}

'''+key)
key='    int root_run = 0;'
replace(key,'''    // Keep argument validation and encoder setup intact. Never ask a
    // subclass for its length. These exact roots have no children.
    if ((PyDict_CheckExact(obj) && PyDict_GET_SIZE(obj) == 0) ||
        (PyList_CheckExact(obj) && PyList_GET_SIZE(obj) == 0) ||
        (PyTuple_CheckExact(obj) && PyTuple_GET_SIZE(obj) == 0)) {
        EmptyResults *r = PyType_GetModuleState(Py_TYPE(op));
        if (!r) return NULL;
        PyObject *result = PyDict_CheckExact(obj) ? r->empty_dict : r->empty_array;
        if (result) return Py_NewRef(result);
    }
'''+key)
replace('PyType_FromSpec(&PyEncoderType_spec);','PyType_FromModuleAndSpec(module, &PyEncoderType_spec, NULL);')
key='    PyObject *PyScannerType = PyType_FromSpec'
replace(key,'''    EmptyResults *r = PyModule_GetState(module);
    r->empty_dict = Py_BuildValue("(s)", "{}");
    if (!r->empty_dict) return -1;
    r->empty_array = Py_BuildValue("(s)", "[]");
    if (!r->empty_array) return -1;

'''+key)
replace('    .m_slots = _json_slots,','''    .m_slots = _json_slots,
    .m_size = sizeof(EmptyResults),
    .m_traverse = empty_visit,
    .m_clear = empty_clear,''')
Path('emptyfast.c').write_text(s)
if '--source-only' in sys.argv: sys.exit(0)
inc=sysconfig.get_path('include')
subprocess.run(['gcc','-O3','-fPIC','-shared','-I'+inc,'-I'+inc+'/internal',
    '-DDEFER_FLOAT=1','-DARRAY_RUNS=1','emptyfast.c','decimal_c.c','regpack.o',
    '-o','emptyfast.so'],check=True)
