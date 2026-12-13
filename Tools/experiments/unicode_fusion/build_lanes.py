"""Build classification-only and grouped-replay variants from direct tiles."""
from pathlib import Path
import shutil,sys,subprocess
for name in sys.argv[2:] or ['split','group','compact']:
    dest=Path('lanes_'+name)
    dest.mkdir(exist_ok=True)
    mode=name.removeprefix('clock_')
    src=Path('direct_'+('clock_' if name.startswith('clock_') else 'batch_')+
             ('compact' if mode=='compact' else 'keep'))
    for f in ['runs.h','builder.h','producers.c','fused_tile.h']:
        shutil.copy(src/f,dest/f)
    shutil.copy('lanes.h',dest)
    def edit(s,a,b):
        assert s.count(a)==1,a
        return s.replace(a,b)
    s=(src/'common.c').read_text()
    s=edit(s,'MASKED_SLICES };','MASKED_SLICES, GROUPED_SLICES };')
    s=edit(s,'if (code[i].op == MASKED_SLICES)', 'if (code[i].op == MASKED_SLICES || code[i].op == GROUPED_SLICES)')
    (dest/'common.c').write_text(s)
    s=edit((src/'transform.h').read_text(),'        case MASKED_SLICES:', '        case GROUPED_SLICES:\n        case MASKED_SLICES:')
    (dest/'transform.h').write_text(s)
    s=(src/'batch.h').read_text()
    marker='static int\nscan_fields('
    s=edit(s,marker,'#include "lanes.h"\n\n'+marker)
    marker='    Py_ssize_t length = 0;'
    s=edit(s,marker,'''    PyObject *first_field = PyTuple_GET_ITEM(src,0);
    if (!t->out.data && PyUnicode_CheckExact(first_field)) {
        Py_ssize_t width = PyUnicode_GET_LENGTH(first_field)-2;
        if ((width==16 || width==32) && plan_lanes(t,ins,width)) return 1;
    }
'''+marker)
    marker='    else {\n#ifdef BATCH_RESCAN'
    s=edit(s,marker,'''    else if (ins->op == GROUPED_SLICES) {
        unsigned width = PyUnicode_GET_LENGTH(PyTuple_GET_ITEM(src,0))-2;
        if (!write_lanes(t,ins,width)) return 0;
    }
'''+marker)
    (dest/'batch.h').write_text(s)
    flag={'split':'-DSPLIT_LANES','group':'','adaptive':'-DADAPT_LANES','compact':'-DCOMPACT_LANES'}[mode]
    (dest/'common.sh').write_text(edit((src/'common.sh').read_text(),'gcc "$@"','gcc "$@" '+flag))
    subprocess.run(['bash','common.sh',str(Path(sys.argv[1]).resolve())],cwd=dest,check=True)
