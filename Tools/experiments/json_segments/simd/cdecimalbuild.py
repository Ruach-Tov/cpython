import subprocess as sp,sysconfig
inc=sysconfig.get_path('include')
sp.run(['patch','-s','-o','numeric.c','nested.c','numeric.patch'],check=True)
sp.run(['python3','decimalpowers.py'],check=True)
sp.run(['gcc','-O3','-fPIC','-I'+inc,'-I'+inc+'/internal','-DDEFER_FLOAT=1','-DARRAY_RUNS=1','-c','numeric.c','-o','cnum.o'],check=True)
for name,flags in [('cdecimal',[]),('portable',['-DPORTABLE_MULTIPLY','-pedantic-errors'])]:
 sp.run(['gcc','-std=c11','-O3','-fPIC','-shared',*flags,'decimal_c.c','cnum.o','regpack.o','-o',name+'.so'],check=True)
