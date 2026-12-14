set -eu
cd v5
python3 ../prepare.py
gcc -O2 -fPIC -I"$TREE" -I"$TREE/Include" -I"$TREE/Include/internal" -I. -I.. -DDEFER_FLOAT=1 -DARRAY_RUNS=1 -DVECTOR_MIN=16 -c prepared.c -o prepared.o
gcc -shared prepared.o splitsinks-316.o regpack.o emit8.o -o ../prepared.so
