"""Derive isolated packing experiments from the v2 adaptive build."""
from pathlib import Path
import shutil,subprocess,sys

def edit(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)

for mode in sys.argv[2:] or ('mask','libc','vector'):
    dest=Path('var_'+mode)
    dest.mkdir(exist_ok=True)
    src=Path('lanes_adaptive')
    for f in ['runs.h','builder.h','producers.c','fused_tile.h','lanes.h']:
        shutil.copy(src/f,dest/f)
    shutil.copy('variable.h',dest)
    c=edit((src/'common.c').read_text(),'GROUPED_SLICES };','GROUPED_SLICES, VARIABLE_SLICES };')
    c=edit(c,'if (code[i].op == MASKED_SLICES','if (code[i].op == VARIABLE_SLICES || code[i].op == MASKED_SLICES')
    (dest/'common.c').write_text(c)
    s=edit((src/'transform.h').read_text(),'        case GROUPED_SLICES:', '        case VARIABLE_SLICES:\n        case GROUPED_SLICES:')
    (dest/'transform.h').write_text(s)
    s=edit((src/'batch.h').read_text(),'#include "lanes.h"','#include "lanes.h"\n#include "variable.h"')
    marker='    PyObject *first_field = PyTuple_GET_ITEM(src,0);'
    s=edit(s,marker,'    if (!t->out.data && try_variable(t,ins)) return 1;\n'+marker)
    marker='    else if (ins->op == GROUPED_SLICES) {'
    s=edit(s,marker,'    else if (ins->op == VARIABLE_SLICES) {\n        if (!write_variable(t,ins)) return 0;\n    }\n'+marker)
    (dest/'batch.h').write_text(s)
    flag={'mask':'','libc':'-DPACK_LIBC','vector':'-DPACK_VECTOR'}[mode]
    (dest/'common.sh').write_text(edit((src/'common.sh').read_text(),'gcc "$@"','gcc "$@" '+flag))
    subprocess.run(['bash','common.sh',str(Path(sys.argv[1]).resolve())],cwd=dest,check=True)
