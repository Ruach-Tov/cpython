# Run in a disposable directory containing the generated split v5 sources.
set -eu
: "${TREE:?Absolute path to configured GIL CPython 3.16 tree}"
for n in splitcore splitsinks; do
    grep -q '^#define PyUnstable_Object_IsUniquelyReferenced' "$n.c"
    grep -q '^typedef _PyUnicodeWriter PyUnicodeWriter;' "$n.c"
    sed '12d;32,53d;s/_PyImport_GetModuleAttr/PyImport_ImportModuleAttr/;s/#include "pycore_runtime.h"/#include "pycore_critical_section.h"\n#include "pycore_pyerrors.h"\n#include "pycore_runtime.h"/' "$n.c" > "$n-316.c"
    gcc "${OPT:--O2}" -fPIC -I"$TREE" -I"$TREE/Include" -I"$TREE/Include/internal" -I. \
        -DDEFER_FLOAT=1 -DARRAY_RUNS=1 -DVECTOR_MIN=16 -c "$n-316.c" -o "$n-316.o"
done
gcc -shared splitcore-316.o splitsinks-316.o regpack.o emit8.o -o v5.so
