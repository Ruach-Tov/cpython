import subprocess as sp,sysconfig
inc=sysconfig.get_path('include')
sp.run(['patch','-s','-o','numeric.c','nested.c','numeric.patch'],check=True)
sp.run(['g++','-O3','-std=c++17','-fPIC','-c','decimal.cpp'],check=True)
for name,defer,runs in [('deferred',1,0),('runs',0,1),('combinednum',1,1)]:
 sp.run(['gcc','-O3','-fPIC','-shared','-I'+inc,'-I'+inc+'/internal',
         f'-DDEFER_FLOAT={defer}',f'-DARRAY_RUNS={runs}','numeric.c','regpack.o',
         *(['decimal.o','-lstdc++'] if defer else []),'-o',name+'.so'],check=True)
