"""Build private CPU-time instrumentation for successful single-thread calls."""
from pathlib import Path
import sys,shutil,subprocess

def edit(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)

for mode in ('keep','compact','stage'):
    dest=Path('clock_'+mode)
    dest.mkdir(exist_ok=True)
    src=Path('pre_class' if mode=='stage' else 'batch_'+mode)
    for name in ['runs.h','builder.h','common.sh','producers.c']:
        shutil.copy(name,dest/name)
    if mode!='stage':
        shutil.copy(src/'batch.h',dest/'batch.h')
    c=(src/'common.c').read_text()
    t=(src/'transform.h').read_text()
    c=edit(c,'#include "transform.h"','''#include <time.h>
uint64_t phase_ns[5];
static uint64_t last_stamp;
static void mark(int phase)
{
    struct timespec ts;
    clock_gettime(CLOCK_THREAD_CPUTIME_ID,&ts);
    uint64_t now = (uint64_t)ts.tv_sec*1000000000 + ts.tv_nsec;
    if (phase >= 0) phase_ns[phase] += now-last_stamp;
    last_stamp = now;
}
#include "transform.h"''')
    marker='    int ok = producer(&builder, context);'
    c=edit(c,marker,'    mark(-1);\n'+marker+'\n    mark(0);')
    c=edit(c,'    result = bytes ? PyBytes_FromStringAndSize(NULL, size.size)','    mark(1);\n    result = bytes ? PyBytes_FromStringAndSize(NULL, size.size)')
    c=edit(c,'    Output out = {bytes ?', '    mark(2);\n    Output out = {bytes ?')
    c=edit(c,'done:\n    for (Py_ssize_t i = 0; i < n; i++) {','done:\n    mark(3);\n    for (Py_ssize_t i = 0; i < n; i++) {')
    c=edit(c,'    if (code != local) PyMem_Free(code);','    if (code != local) PyMem_Free(code);\n    mark(4);')
    t=edit(t,'    PyObject *result = bytes ? PyBytes_FromStringAndSize(NULL,t.size.size)','    mark(1);\n    PyObject *result = bytes ? PyBytes_FromStringAndSize(NULL,t.size.size)')
    t=edit(t,'    t.out = (Output){bytes ?', '    mark(2);\n    t.out = (Output){bytes ?')
    (dest/'common.c').write_text(c)
    (dest/'transform.h').write_text(t)
    subprocess.run(['bash','common.sh',str(Path(sys.argv[1]).resolve())],cwd=dest,check=True)
