"""Control for the cost of two conversions using the very same formatter."""
from pathlib import Path
import sysconfig,subprocess
s=Path('nested.c').read_text()
i=s.index('    char *formatted = NULL;',s.index('scalar_number(PyObject'))
j=s.index('    const char *src;',i)
s=s[:i]+'''    extern int json_decimal(double, char *);
    char formatted[32];
'''+s[j:]
i=s.index('        double d = PyFloat_AS_DOUBLE(v);',i)
j=s.index('    size_t len = strlen(src);',i)
s=s[:i]+'''        int n = json_decimal(PyFloat_AS_DOUBLE(v),formatted);
        formatted[n] = 0;
        src = formatted;
    }
'''+s[j:]
s=s.replace('    PyMem_Free(formatted);','')
Path('staged.c').write_text(s)
inc=sysconfig.get_path('include')
subprocess.run(['gcc','-O3','-fPIC','-shared','-I'+inc,'-I'+inc+'/internal',
                'staged.c','regpack.o','decimal.o','-lstdc++','-o','staged.so'],check=True)
