set -eu
inc=$(python3 -c 'import sysconfig;print(sysconfig.get_path("include"))')
flags='-O2 -g -fPIC -fsanitize=address,undefined -fno-sanitize-recover=all'
gcc $flags -DDEFER_FLOAT=1 -DARRAY_RUNS=1 -I"$inc" -I"$inc/internal" -c numeric.c -o decnumsan.o
gcc $flags -shared decnumsan.o decimal_c.c regpack.o -o decsan.so
gcc $flags -DPORTABLE_MULTIPLY -shared decnumsan.o decimal_c.c regpack.o -o decportable.so
export ASAN_OPTIONS=detect_leaks=0
export LD_PRELOAD=$(gcc -print-file-name=libasan.so)
export PYTHONMALLOC=malloc
python3 numtest.py decsan decportable
python3 decimalcheck.py decsan decportable
