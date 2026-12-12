set -eu
inc=$(python3 -c 'import sysconfig;print(sysconfig.get_path("include"))')
flags='-O2 -g -fPIC -fsanitize=address,undefined -fno-sanitize-recover=all'
g++ -std=c++17 $flags -c decimal.cpp -o decimalsan.o
gcc $flags -DDEFER_FLOAT=1 -DARRAY_RUNS=1 -I"$inc" -I"$inc/internal" -shared numeric.c decimalsan.o regpack.o -lstdc++ -o numsan.so
sed 's@\./nested.so@./numsan.so@g' nestedtest.py > numsancheck.py
export ASAN_OPTIONS=detect_leaks=0
export LD_PRELOAD=$(gcc -print-file-name=libasan.so)
export PYTHONMALLOC=malloc
python3 numtest.py numsan
python3 numsancheck.py
