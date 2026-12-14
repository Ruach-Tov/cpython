set -eu
cd v5
sed -e '1i unsigned long constructors, hits, dict_calls, bindings;' \
    -e '/s = (PyEncoderObject \*)type->tp_alloc/i\    constructors++;' \
    -e 's/"prepared.h"/"prepared.h.tmp"/' prepared.c >counted.c
sed 's/#include "lazy.h"/#include "counted.h"/' ../prepared.h >prepared.h.tmp
sed -e '/PyObject \*out = try_plan/i\    hits++;' \
    -e '/PyObject \*markers = PyDict_New/i\    dict_calls++;' \
    -e '/PyObject \*method = markers/i\    if (markers) bindings++;' \
    ../lazy.h >counted.h
gcc -O2 -fPIC -I"$TREE" -I"$TREE/Include" -I"$TREE/Include/internal" -I. -I.. -DDEFER_FLOAT=1 -DARRAY_RUNS=1 -DVECTOR_MIN=16 -c counted.c -o counted.o
gcc -shared counted.o splitsinks-316.o regpack.o emit8.o -o ../counted.so
