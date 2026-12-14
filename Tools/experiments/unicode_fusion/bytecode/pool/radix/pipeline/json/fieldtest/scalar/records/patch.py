from pathlib import Path
import sys
path = Path(sys.argv[1])
s = path.read_text()
def before(key, source):
    global s
    assert s.count(key) == 1, key
    s = s.replace(key, source + '\n' + key)
before('#define NP_DEPTH', Path('records.h').read_text())
before('    int root_run;', '    RecordPlan *records;\n    int attempted;')
before('static int\nnp_visit(', Path('plan.h').read_text())
def replace(old, new):
    global s
    assert s.count(old) == 1, old
    s = s.replace(old, new)

replace('        for (Py_ssize_t i=0; i<n; i++)\n            if (!np_visit', '''
        Py_ssize_t start = 0;
        /* Attempt once, so even a transient allocation failure cannot
         * select a later occurrence of an aliased sequence. */
        if (n >= 4 && !p->attempted && PyDict_CheckExact(items[0])) {
            p->attempted = 1;
            p->records = record_plan(p, v, items, n);
            if (p->records) {
                start = p->records->count;
                ok = record_size(p, p->records, items, start, depth+1);
            }
        }
        for (Py_ssize_t i=start; ok && i<n; i++)
            if (!np_visit''')
before('static void\nnp_emit(', Path('emit.h').read_text())
before('        // If the first child is scalar', '''
        Py_ssize_t start = 0;
        if (p->records && p->records->sequence == v) {
            start = p->records->count;
            record_emit(p, p->records, start);
        }''')
replace('        for (Py_ssize_t i=0; i<n; i++) {\n            if (i) np_sep(p,p->enc->item_separator);',
        '        for (Py_ssize_t i=start; i<n; i++) {\n            if (i) np_sep(p,p->enc->item_separator);')
before('    if (p.ops != p.local)', '    if (p.records) PyMem_Free(p.records);')
path.write_text(s)
