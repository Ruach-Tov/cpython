"""Build diagnostic variants without replacing the current extension."""
from pathlib import Path
import shutil, subprocess, sys

def edit(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new)

for mode in sys.argv[2:] or ['keep','rescan','remask','ir']:
    dest=Path('batch_'+mode)
    dest.mkdir(exist_ok=True)
    for f in 'runs.h producers.c builder.h batch.h'.split():
        shutil.copy(f,dest/f)
    s=Path('common.c').read_text()
    s=edit(s,'DENSE_UTF8, ASCII_SLICES','DENSE_UTF8, ASCII_SLICES, MASKED_SLICES')
    s=edit(s,'        Run *rows;', '        void *batch;\n        Run *rows;')
    marker='        Py_XDECREF(code[i].source);'
    s=edit(s,marker,'        if (code[i].op == MASKED_SLICES) PyMem_Free(code[i].state.batch);\n'+marker)
    (dest/'common.c').write_text(s)
    s=Path('transform.h').read_text()
    marker='static inline int\nfiltered_ascii('
    s=edit(s,marker,'''/* A long field may finish in an ordinary partial vector. */
static VEC int
ordinary_tail(const char *src, Py_ssize_t n)
{
    __m512i x = _mm512_mask_loadu_epi8(_mm512_set1_epi8(65),_bzhi_u64(~0ULL,n),src);
    return !filter_mask(x,2);
}

'''+marker)
    marker='        n -= plain;'
    s=edit(s,marker,marker+'''
        if (n < 64 && ordinary_tail(src,n)) return put_ascii(t,src,n);''')
    marker='static int\nwalk_filters('
    s=edit(s,marker,'#include "batch.h"\n\n'+marker)
    s=edit(s,'        case SLICES:', '''        case MASKED_SLICES:
            if (!replay_fields(t,&code[i])) return 0;
            break;
        case SLICES:
            if (!t->out.data && path == 2 && scan_fields(t,&code[i])) break;''')
    (dest/'transform.h').write_text(s)
    flags={'keep':'','remask':'-DBATCH_REMASK','rescan':'-DBATCH_RESCAN','ir':'-DBATCH_IR ../batch_masks.o'}[mode]
    if mode=='ir':
        subprocess.run([sys.executable,'prefix_llvm.py','batch_masks'],check=True)
    s=edit(Path('common.sh').read_text(),'gcc "$@"','gcc "$@" '+flags)
    (dest/'common.sh').write_text(s)
    subprocess.run(['bash','common.sh',str(Path(sys.argv[1]).resolve())],cwd=dest,check=True)
