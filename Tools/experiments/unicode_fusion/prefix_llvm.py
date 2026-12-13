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
check(f('CreateMemoryBufferWithContentsOfFile',I,S,P,P)(b'json_prefix.ll',byref(buf),byref(err)))
check(f('ParseIRInContext',I,P,P,P,P)(f('ContextCreate',P)(),buf,byref(m),byref(err)))
check(f('VerifyModule',I,P,I,P)(m,2,byref(err)))
tr=b'x86_64-pc-linux-gnu'
check(f('GetTargetFromTriple',I,S,P,P)(tr,byref(t),byref(err)))
tm=f('CreateTargetMachine',P,P,S,S,S,I,I,I)(t,tr,b'generic',b'+avx512f,+avx512bw',3,2,0)
check(f('TargetMachineEmitToFile',I,P,P,S,I,P)(tm,m,b'json_prefix.o',1,byref(err)))
