import sys,sysconfig,subprocess
if sys.version_info[:3] != (3,12,16) or sys.platform != "linux" or not __debug__:
    raise SystemExit("Use Linux CPython 3.12.16 without -O")
if not set('avx512f avx512bw avx512vl avx512_vbmi2 bmi2 popcnt'.split())<=set(open('/proc/cpuinfo').read().split()):
    raise SystemExit('Requires AVX-512 VBMI2, VL, BW, F, BMI2 and POPCNT')
legacy = '--v1' in sys.argv
if legacy:
    sys.argv.remove('--v1')
elif not set('avx512dq avx512cd avx512ifma'.split()) <= set(open('/proc/cpuinfo').read().split()):
    raise SystemExit('v5 also requires AVX-512 DQ, CD and IFMA')
if len(sys.argv) != 4:
    raise SystemExit('usage: python3 build.py [--v1] old.c parent.c branch.c')
from ctypes import *
from pathlib import Path
l=CDLL('libLLVM.so.19.1')
P=c_void_p;S=c_char_p;I=c_int
def f(name,ret,*args):
 fn=getattr(l,'LLVM'+name);fn.restype=ret;fn.argtypes=args;return fn
for x in ['TargetInfo','Target','TargetMC','AsmPrinter']:f('InitializeX86'+x,None)()
buf=P();err=S();m=P();t=P()
def check(r):
 if r:raise ValueError(err.value)
check(f('CreateMemoryBufferWithContentsOfFile',I,S,P,P)(b'regpack.ll',byref(buf),byref(err)))
check(f('ParseIRInContext',I,P,P,P,P)(f('ContextCreate',P)(),buf,byref(m),byref(err)))
check(f('VerifyModule',I,P,I,P)(m,2,byref(err)))
tr=b'x86_64-pc-linux-gnu'
check(f('GetTargetFromTriple',I,S,P,P)(tr,byref(t),byref(err)))
tm=f('CreateTargetMachine',P,P,S,S,S,I,I,I)(t,tr,b'generic',b'+avx512f,+avx512bw,+avx512vl,+avx512vbmi2,+popcnt,+bmi2',3,2,0)
check(f('TargetMachineEmitToFile',I,P,P,S,I,P)(tm,m,b'regpack.o',1,byref(err)))


from build_compat import adapt
old, baseline, branch = (Path(x).read_text() for x in sys.argv[1:])
Path('irtrial.c').write_text(adapt(old, branch, True))
subprocess.run(['patch','--fuzz=0','irtrial.c','emitter.patch'], check=True)

def build(name,code):
 Path(name+'.c').write_text(code)
 inc=sysconfig.get_path('include')
 subprocess.run(['gcc','-O3','-shared','-fPIC','-I'+inc,'-I'+inc+'/internal',name+'.c','regpack.o','-o',name+'.so'],check=True)
def source(fused=True,plans=False):
 s=Path('irtrial.c').read_text()
 h=Path('vecsize.h').read_text()
 if not plans:h=h.replace('PLAN_INIT','').replace('PLAN_SAVE','')
 s=s.replace('#define JSON_LEAF_MIN',h+'\n#define JSON_LEAF_MIN')
 for a in [0,1]:
  if fused:s=s.replace(f' || json_clean_ascii(pystr, {a})','')
 s=s.replace('json_ascii_escaped_size(input, PyUnicode_1BYTE_KIND, input_chars)','vsize(writer,input,input_chars,1)')
 s=s.replace('PyUnicode_IS_ASCII(pystr) && input_chars >= size_min','kind == PyUnicode_1BYTE_KIND && input_chars >= size_min').replace('json_raw_ascii_size(pystr)','vsize(writer,input,input_chars,0)')
 return s

def plan(cache,resume):
 s=source(True,True)
 s='#define RESUME '+str(resume)+'\n'+s
 h=Path('emitmask.h').read_text()
 ty,h=h.split('\n',1)
 s=s.replace('/* Keep small',ty+'\n/* Keep small').replace('static VEC Py_ssize_t vsize',h+'\nstatic VEC Py_ssize_t vsize')
 s=s.replace('source, int ascii_only)','source, int ascii_only, const Masks *saved)').replace('pos = emitpair(p,pos,input,n,map);','pos = replay(p,pos,input,n,map,saved);')
 if cache:
  s=s.replace('PyObject *text;','PyObject *text;').replace('} JSONPart;', '    size_t idx;\n} JSONPart;').replace('} JSONWriter;', '    Masks *arena; size_t cap, usedm, pending;\n} JSONWriter;')
  s=s.replace('PyMem_Free(writer->parts);','PyMem_Free(writer->arena); PyMem_Free(writer->parts);').replace('if (writer->parts == NULL) {\n        return tail;', 'if (writer->parts == NULL) {\n        PyMem_Free(writer->arena); return tail;')
  s=s.replace('PLAN_INIT','''size_t blocks = (n+63)/64;
    Masks *dest=NULL;
    w->pending=0;
    if ((w->seen_escape || w->parts) && blocks && w->usedm+blocks <= PY_SSIZE_T_MAX/(2*sizeof(Masks))) {
        if(w->cap < w->usedm+blocks) {
            size_t cap=Py_MAX(64,Py_MAX(w->cap*2,w->usedm+blocks));
            Masks *m=PyMem_Realloc(w->arena,cap*sizeof(Masks));
            if(m){ w->arena=m; w->cap=cap; }
        }
        if(w->cap>=w->usedm+blocks) { dest=w->arena+w->usedm; w->pending=blocks; }
    }''').replace('PLAN_SAVE','if(dest)dest[i/64]=(Masks){s,h};')
  s=s.replace('if (writer->last_escape == pystr)', 'writer->pending=0;\n    if (writer->last_escape == pystr)')
  s=s.replace('(JSONPart){Py_NewRef(value), escaped_size};','''(JSONPart){Py_NewRef(value),escaped_size,escaped_size && writer->pending ? writer->usedm+1 : 0};
    if(escaped_size)writer->usedm+=writer->pending;
    writer->pending=0;''')
  arg='part.idx ? writer->arena+(part.idx-1) : NULL'
 else:
  s=s.replace('PLAN_INIT','').replace('PLAN_SAVE','')
  arg='NULL'
 return s.replace('part.text, writer->ascii_only);','part.text, writer->ascii_only, '+arg+');')

def hybrid(k,cache):
 s=plan(cache,3)
 a=s.index('            static const uint64_t enc')
 b=s.index('#elif RESUME==2',a)
 c=s.index('#endif',b)
 s=s[:a]+'            if(__builtin_popcountll(h)>4) {\n'+s[a:b]+'            }\n'+s[s.index('\n',b):c]+s[c:]
 if k=='lean':
  s=s.replace('Masks *arena','uint64_t *arena').replace('Masks *m=PyMem_Realloc','uint64_t *m=PyMem_Realloc').replace('sizeof(Masks)','sizeof(uint64_t)').replace('Masks *dest=NULL;','uint64_t *dest=NULL; uint64_t anyhex=0;').replace('const Masks *saved','const uint64_t *saved').replace('s=saved[i/64].shortbits; h=saved[i/64].hex;', 's=saved[i/64]; h=0;').replace('if(dest)dest[i/64]=(Masks){s,h};','if(dest) { dest[i/64]=s; anyhex|=h; }').replace('    return total;\n}', '    if(anyhex)w->pending=0;\n    return total;\n}',1)
 if k in ('lean','limit'):
  s=s.replace('if ((w->seen_escape || w->parts)', 'if (n>=1024 && w->usedm+blocks<=16384 && (w->seen_escape || w->parts)')
 return s

if not legacy:
    # Generate only the sources needed for v5. Keep historical timing
    # binaries out of the default build and link the core first.
    Path('lean.c').write_text(hybrid('lean', True))
    def stage(name):
        subprocess.run([sys.executable, name+'.py', '--source-only'], check=True)
    for name in ('combined', 'memo', 'arraybuild', 'scalarbuild', 'nestedbuild'):
        stage(name)
    subprocess.run(['patch', '--batch', '--fuzz=0', '-o', 'numeric.c',
                    'nested.c', 'numeric.patch'], check=True)
    for name in ('decimalpowers', 'emptybuild', 'widthbuild', 'emitbuild',
                 'utf8build', 'firstbuild'):
        stage(name)
    subprocess.run([sys.executable, 'splitbuild.py', '--default'], check=True)
    print('json-simd-v5: split.so')
    sys.exit(0)

build('new312', adapt(old, baseline, False).replace('\n\n\n#define PyEncoderObject_CAST','\n\n#define PyEncoderObject_CAST',1))
build('regpack', Path('irtrial.c').read_text())
build('vfuse', source())
for variant in ('again','full','lean','limit'):
    build(variant, hybrid(variant, variant != 'again'))
