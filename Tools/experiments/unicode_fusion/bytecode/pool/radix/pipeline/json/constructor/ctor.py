from pathlib import Path
import sys
modules=Path(sys.argv[1])/'Modules'
source=(modules/'_json.c').read_text()
clinic=(modules/'clinic/_json.c.h').read_text()
v=Path('splitcore-316.c').read_text()
start='static PyObject *\nencoder_new('
end='/* indent_cache is a list'
ctor='static PyObject *\nencoder_new_impl('
a=source.index(ctor)
b=source.index(end,a)
assert source[source.index('    if (markers != Py_None',a):b]==v[v.index('    if (markers != Py_None',v.rindex(start)):v.index(end)]
v=v[:v.rindex(start)]+'#include "pycore_modsupport.h"\n'+clinic[clinic.index(ctor):]+'\n'+source[a:b]+v[v.index(end):]
a='    {Py_tp_new, encoder_new},'
b='    .slots = PyEncoderType_slots'
v=v[:v.index(a)]+source[source.index(a):source.index(b)]+v[v.index(b):]
Path('ctor.c').write_text(v)
