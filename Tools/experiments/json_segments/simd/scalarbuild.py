import reservationbuild as b
from pathlib import Path
s=Path('checkedarray.c').read_text()
key='static PyObject *\nplan_array(PyObject *seq, PyObject *separator, int ascii)'
assert s.count(key)==1
s=s.replace(key,Path('scalarplan.h').read_text()+'\n'+key[:-1]+', int allow_nan)')
i=s.index('    if (!plan_supported(items[0]))')
j=s.index('    // 0 copies',i)
s=s[:i]+'''    for (Py_ssize_t i=0; i<n; i++) {
        if (!plan_supported(items[i]))
            return scalar_array(seq,separator,ascii,allow_nan,i);
    }
'''+s[j:]
s=s.replace('self->fast_encode == write_escaped_ascii);\n        Py_END_CRITICAL_SECTION_SEQUENCE_FAST();','self->fast_encode == write_escaped_ascii, self->allow_nan);\n        Py_END_CRITICAL_SECTION_SEQUENCE_FAST();')
b.src=s[s.index('#define PREFLIGHT'):]
b.build('scalar',128,32,0)
