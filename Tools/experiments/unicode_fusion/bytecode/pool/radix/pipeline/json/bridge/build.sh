set -eu
: "${TREE:?configured Weave pipeline tree}"
sed -n '/^weave_parse_digits(/,/^}/p' "$TREE/Python/ceval_macros.h" >digits.tmp
{ echo 'static inline int'; cat digits.tmp; } >parse.h
rm digits.tmp
sed '/^static PyMethodDef speedups_methods\[\] = {/i #include "bridge.h"
     /^static PyMethodDef speedups_methods\[\] = {/a\    {"try_weave", try_weave, METH_VARARGS, NULL},
' splitcore-316.c > bridge.c
gcc "${OPT:--O2}" -fPIC -I"$TREE" -I"$TREE/Include" -I"$TREE/Include/internal" -I. \
  -DDEFER_FLOAT=1 -DARRAY_RUNS=1 -DVECTOR_MIN=16 -c bridge.c -o bridge.o
gcc -shared bridge.o splitsinks-316.o regpack.o emit8.o -o bridge.so
