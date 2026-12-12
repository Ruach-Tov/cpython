import firstbuild as b
i=b.src.index('    const Py_UCS1 *data =',b.src.index('json_clean_ascii(PyObject *value'))
j=b.src.index('\n}',i)
b.src=b.src[:i]+'''    if (length > (PY_SSIZE_T_MAX-2)/6) return 0;
    JSONWriter tmp = {0};
    return vsize(&tmp, PyUnicode_1BYTE_DATA(value), length, ascii_only) == length+2;'''+b.src[j:]
b.build('probe',128,32,0)
from firstbench import *
import _json
p={k:load('./'+k+'.so') for k in ['chosen','probe']}
p['stock']=_json
for sh in ['tail','repeat']:
 for mode in ['sparse','half','clean']:
  for n in [128,256,1024,4096,65536]:
   for a in [True,False]:run(sh,n,make(n,sh,mode),a,p,17,900000,mode)
