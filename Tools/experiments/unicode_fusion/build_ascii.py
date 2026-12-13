"""Generate a separate profiling extension, leaving the original untouched."""
from pathlib import Path
import shutil, subprocess, sys
dest = Path('ascii_probe')
dest.mkdir(exist_ok=True)
for f in 'common.sh runs.h producers.c builder.h ascii_probe.h'.split():
    shutil.copy(f,dest/f)
def edit(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
s = Path('transform.h').read_text()
s = edit(s,'static int\nwalk_filters(', '#include "ascii_probe.h"\nstatic int\nwalk_filters(')
s = edit(s,'''        case SLICES:
            for (Py_ssize_t j=0; j<PyTuple_GET_SIZE(src); j++) {
                if (!filtered_string(t,path,PyTuple_GET_ITEM(src,j),1)) return 0;
            }
            break;''','''        case SLICES: {
            const int mode = path == 2 ? probe_mode : 0;
            Py_ssize_t before = t->size.size, length;
            if (t->out.data && code[i].length) {
                if (mode == 2 && !plain_batch(src,mode,&length)) return 0;
                if (!copy_batch(t,src)) return 0;
                break;
            }
            if (!t->out.data && mode >= 2 && plain_batch(src,mode,&length)) {
                if (reserve(&t->size,length) < 0) return 0;
                code[i].length = 1;
                break;
            }
            for (Py_ssize_t j=0; j<PyTuple_GET_SIZE(src); j++) {
                if (!filtered_string(t,path,PyTuple_GET_ITEM(src,j),1)) return 0;
            }
            /* Escapes only grow, so equality proves the identity for ASCII. */
            if (!t->out.data && mode == 1 && plain_batch(src,mode,&length) &&
                t->size.size-before == length) code[i].length = 1;
            break;
        }''')
s = edit(s,'    if (!walk_filters(&t,code,n)) {', '''    uint64_t t0 = stamp();
    if (!walk_filters(&t,code,n)) {''')
s = edit(s,'    PyObject *result = bytes ?', '''    uint64_t t1 = stamp();
    PyObject *result = bytes ?''')
s = edit(s,'    if (!walk_filters(&t,code,n) ||', '''    uint64_t t2 = stamp();
    if (!walk_filters(&t,code,n) ||''')
s = edit(s,'    return result;', '''    uint64_t t3 = stamp();
    stage_ns[0]+=t1-t0; stage_ns[1]+=t2-t1; stage_ns[2]+=t3-t2; stage_ns[3]++;
    return result;''')
(dest/'transform.h').write_text(s)
s = Path('common.c').read_text()
s = edit(s,'    /* Collection is complete.', '    uint64_t t0=stamp();\n    /* Collection is complete.')
s = edit(s,'    result = bytes ?', '    uint64_t t1=stamp();\n    result = bytes ?')
s = edit(s,'    Output out = {bytes ?', '    uint64_t t2=stamp();\n    Output out = {bytes ?')
s = edit(s,'    goto done;\nunsupported:', '''    uint64_t t3=stamp();
    stage_ns[0]+=t1-t0; stage_ns[1]+=t2-t1; stage_ns[2]+=t3-t2; stage_ns[3]++;
    goto done;
unsupported:''')
(dest/'common.c').write_text(s)
subprocess.run(['bash','common.sh',str(Path(sys.argv[1]).resolve())],cwd=dest,check=True)
