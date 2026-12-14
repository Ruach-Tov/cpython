set -eu
cd v5
python3 ../ctor.py "$TREE"
gcc -O2 -fPIC -I"$TREE" -I"$TREE/Include" -I"$TREE/Include/internal" -I. -DDEFER_FLOAT=1 -DARRAY_RUNS=1 -DVECTOR_MIN=16 -c ctor.c -o ctor.o
gcc -shared ctor.o splitsinks-316.o regpack.o emit8.o -o ../ctor.so
