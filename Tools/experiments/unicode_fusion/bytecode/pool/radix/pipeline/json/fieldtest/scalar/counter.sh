set -eu
v="$LAZY/v5"
cd auto
sed -e '1i unsigned long constructors, hits, dict_calls, bindings, atoms;' \
    -e '/s = (PyEncoderObject \*)type->tp_alloc/i\    constructors++;' \
    -e '/return scalar_root(self, obj);/i\        atoms++;' \
    -e 's/"prepared.h"/"prepared.h.tmp"/' Modules/combined_json.c >Modules/counted.c
sed 's/#include "lazy.h"/#include "counted.h"/' "$LAZY/prepared.h" >Modules/prepared.h.tmp
sed -e '/PyObject \*out = try_plan/i\    hits++;' \
    -e '/PyObject \*markers = PyDict_New/i\    dict_calls++;' \
    -e '/PyObject \*method = markers/i\    if (markers) bindings++;' \
    "$LAZY/lazy.h" >Modules/counted.h
gcc -O2 -fPIC -I. -IInclude -IInclude/internal -IModules -I"$v" -I"$LAZY" -DDEFER_FLOAT=1 -DARRAY_RUNS=1 -DVECTOR_MIN=16 -c Modules/counted.c -o Modules/counted.o
gcc -Xlinker -export-dynamic -o counted Programs/python.o Modules/current_scan.o Modules/counted.o "$v/splitsinks-316.o" "$v/regpack.o" "$v/emit8.o" -Wl,--whole-archive libpython3.16.a -Wl,--no-whole-archive -ldl -lm
