"""Patch only a disposable copy of a built 3.16 GIL interpreter."""
from pathlib import Path
import sys
tree=Path(sys.argv[1])
v=Path(sys.argv[2])
def span(s, a, b, middle):
    start=s.index(a)
    return s[:start]+middle+s[s.index(b,start):]

# Keep the current CPython scanner, including array_hook and diagnostics.
s=(tree/'Modules/_json.c').read_text()
s=s[:s.index('static PyMethodDef speedups_methods[]')] + '''
int weave_scanner(PyObject *m)
{
    static PyMethodDef methods[] = {
        PY_SCANSTRING_METHODDEF
        {NULL, NULL, 0, NULL}
    };
    if (PyModule_AddFunctions(m, methods) < 0) return -1;
    return PyModule_Add(m, "make_scanner", PyType_FromSpec(&PyScannerType_spec));
}
'''
(tree/'Modules/current_scan.c').write_text(s)
s=(v/'prepared.c').read_text()
s=span(s,'    {"try_stream",','    {"encode_basestring_ascii",','')
s=span(s,'    {"scanstring",','    {NULL, NULL, 0, NULL}', '')
s=span(s,'    PyObject *PyScannerType = PyType_FromSpec','    PyObject *PyEncoderType = PyType_FromModuleAndSpec','''    extern int weave_scanner(PyObject *);
    int rc = weave_scanner(module);
    if (rc < 0) return -1;
''')
s=s.replace('    {Py_mod_exec, _json_exec},','    _Py_ABI_SLOT,\n    {Py_mod_exec, _json_exec},')
(tree/'Modules/combined_json.c').write_text(s)
p=tree/'Programs/python.c'
s=p.read_text().replace('    return Py_BytesMain', '''    extern PyObject *PyInit__json(void);
    if (PyImport_AppendInittab("_json", PyInit__json) < 0) return 1;
    return Py_BytesMain''')
p.write_text(s)
p=tree/'Lib/json/encoder.py'
s=p.read_text().replace('        if self.check_circular:', '''        if _one_shot is True and c_make_encoder is _prepared_type:
            result = _lazy_run(self, o, encode_basestring_ascii)
            if result is not None:
                return result
        if self.check_circular:''',1)
s=s.replace('            _iterencode = c_make_encoder(','''            if c_make_encoder is _prepared_type:
                return _prepared_run(o, markers, self.default, _encoder, indent,
                                     self.key_separator, self.item_separator,
                                     self.sort_keys, self.skipkeys, self.allow_nan)
            _iterencode = c_make_encoder(''')
s+='''
_prepared_type = object()

def _install(owner):
    global _prepared_type, _prepared_run, _lazy_run
    if not hasattr(c_make_encoder, '_run_lazy'):
        return
    plan = c_make_encoder(None, None, encode_basestring_ascii, None,
                          owner.key_separator, owner.item_separator, False, False, True)
    plan._arm(owner)
    _prepared_run = plan._run_prepared
    _lazy_run = plan._run_lazy
    _prepared_type = c_make_encoder
'''
p.write_text(s)
p=tree/'Lib/json/__init__.py'
p.write_text(p.read_text().replace('def dump(obj, fp,', 'encoder._install(_default_encoder)\n\ndef dump(obj, fp,',1))
