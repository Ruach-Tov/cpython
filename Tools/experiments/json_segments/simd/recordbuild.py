from pathlib import Path
import subprocess as sp,sysconfig
inc=sysconfig.get_path('include')
def run(*args):
    sp.run(['gcc','-O3','-fPIC','-I'+inc,'-I'+inc+'/internal','-DDEFER_FLOAT=1','-DARRAY_RUNS=1','-DVECTOR_MIN=16',*args],check=True)
def link(name,*objs):
    run('-shared',*objs,'regpack.o','-o',name+'.so')
run('-std=c11','-c','decimal_c.c','-o','dec.o')
def build(src,name):
    Path(name+'.c').write_text(src)
    run('-c',name+'.c','-o',name+'.o')
src=Path('emptyfast.c').read_text()
build(src,'cache')
link('before','cnum.o','dec.o')
link('after','dec.o','cache.o')
link('cache','cache.o','dec.o')
def nested(s):
    a=s.index('    for (int i=0; i<depth; i++)')
    b=s.index('    Py_ssize_t n = dict ?',a)
    c=s.index('    Py_ssize_t sep =',b)
    s=s[:a]+s[b:c]+s[a:b]+s[c:]
    a=s.index('    if (PyDict_CheckExact(v)) {',s.index('np_emit(Nested *p, PyObject *v)\n{'))
    s=s[:a]+s[a:].replace('        Py_ssize_t pos=0;', '''        if (!PyDict_GET_SIZE(v)) {
            np_bytes(p,"{}",2);
            return;
        }
        Py_ssize_t pos=0;''',1).replace("""        np_char(p,'[');
        Py_ssize_t n=PySequence_Fast_GET_SIZE(v);""","""        Py_ssize_t n=PySequence_Fast_GET_SIZE(v);
        if (!n) {
            np_bytes(p,"[]",2);
            return;
        }
        np_char(p,'[');""",1)
    return s
build(nested(src),'leaf')
link('leaf','leaf.o','dec.o')
build(nested(Path('bothfast.c').read_text()),'leafsimd')
link('leafsimd','leafsimd.o','vectorwidth.o')
# Same compiled layout for guard on/off, one common volatile read.
a=src.index('    // Keep argument validation')
b=src.index('    int root_run = 0;',a)
build('volatile int check_empty = 1;\n'+src[:a]+'    if (check_empty) {\n'+src[a:b]+'    }\n'+src[b:],'toggle')
link('toggle','toggle.o','dec.o')
# Keep compiled code identical and shift the encoder text.
for n in (64,128,192,256,2688,3072):
    Path('pad.s').write_text(f'.text\n.space {n},0x90\n.section .note.GNU-stack,"",@progbits\n')
    run('-c','pad.s','-o','pad.o')
    link('pad'+str(n),'pad.o','cache.o','dec.o')
def early(s):
    # An empty exact container cannot contain an active ancestor.
    a=s.index('    for (int i=0; i<depth; i++)')
    b=s.index('    Py_ssize_t n = dict ?',a)
    c=s.index('    Py_ssize_t sep =',b)
    return s[:a]+s[b:c]+s[a:b]+s[c:]
build(early(Path('bothfast.c').read_text()),'early')
link('early','early.o','vectorwidth.o')
link('orig','dec.o','cnum.o')
# Only bypass the empty dict iterator. Leave sequence handling untouched.
s=Path('bothfast.c').read_text()
a=s.index('    if (PyDict_CheckExact(v)) {',s.index('np_emit(Nested *p, PyObject *v)\n{'))
build(s[:a]+s[a:].replace('        Py_ssize_t pos=0;', '''        if (!PyDict_GET_SIZE(v)) {
            np_bytes(p,"{}",2);
            return;
        }
        Py_ssize_t pos=0;''',1),'dictleaf')
link('dictleaf','dictleaf.o','vectorwidth.o')
