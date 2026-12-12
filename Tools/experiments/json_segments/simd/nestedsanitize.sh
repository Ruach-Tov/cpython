set -eu
inc=$(python3 -c 'import sysconfig; print(sysconfig.get_path("include"))')
gcc -O2 -g -shared -fPIC -I"$inc" -I"$inc/internal" -fsanitize=address,undefined -fno-sanitize-recover=all nested.c regpack.o -o nestedsan.so
sed 's@\./nested.so@./nestedsan.so@g' nestedtest.py > nestedsantest.py
export ASAN_OPTIONS=detect_leaks=0
export LD_PRELOAD=$(gcc -print-file-name=libasan.so)
export PYTHONMALLOC=malloc
python3 nestedsantest.py
python3 fuzz_escape.py ./nestedsan.so --count 500
