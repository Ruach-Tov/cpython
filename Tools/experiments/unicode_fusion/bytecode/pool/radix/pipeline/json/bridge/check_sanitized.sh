# Run after build.sh in the disposable directory. Instrument the new C unit.
set -eu
: "${TREE:?configured Pipeline tree}"
flags="-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer"
gcc -O1 -g -fPIC -I"$TREE" -I"$TREE/Include" -I"$TREE/Include/internal" -I. \
    -DDEFER_FLOAT=1 -DARRAY_RUNS=1 -DVECTOR_MIN=16 $flags -c bridge.c -o instrument.o
mkdir -p sanitized
cp connect.py bench.py test_bridge.py sanitized/
gcc -shared $flags instrument.o splitsinks-316.o regpack.o emit8.o -o sanitized/bridge.so
ASAN_OPTIONS=detect_leaks=0 LD_PRELOAD="$(gcc -print-file-name=libasan.so)" \
    PYTHONMALLOC=malloc "$TREE/python" -X pycache_prefix="$(mktemp -d)" sanitized/test_bridge.py
