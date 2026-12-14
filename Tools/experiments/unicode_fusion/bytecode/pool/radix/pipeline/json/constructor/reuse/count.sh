# Separate single-threaded diagnostic build only.
set -eu
cd v5
sed -e '1i unsigned long weave_constructor_calls;' \
    -e '/s = (PyEncoderObject \*)type->tp_alloc/i\    weave_constructor_calls++;' \
    prepared.c >counted.c
gcc -O2 -fPIC -I"$TREE" -I"$TREE/Include" -I"$TREE/Include/internal" -I. -I.. -DDEFER_FLOAT=1 -DARRAY_RUNS=1 -DVECTOR_MIN=16 -c counted.c -o counted.o
gcc -shared counted.o splitsinks-316.o regpack.o emit8.o -o ../counted.so
