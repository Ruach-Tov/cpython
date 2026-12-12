set -eu
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp widthbuild.py numeric.c emptyfast.c decimal_c.c decimalpowers.inc numeric*.h regpack.o vectorwidth.c widthcheck.py numtest.py nestedtest.py arraytest.py emptycheck.py emptybench.py check.py firstbench.py bench_escape.py elbows.py firstsweep.so cdecimal.so emptyfast.so "$work/"
cd "$work"
python3 widthbuild.py --sanitize
sed 's@\./nested.so@./bothfast.so@g' nestedtest.py > combinedcheck.py
sed "s/'emptyfast'/'bothfast'/g" emptycheck.py > combinedempty.py
export ASAN_OPTIONS=detect_leaks=0
export LD_PRELOAD=$(gcc -print-file-name=libasan.so)
export PYTHONMALLOC=malloc
python3 widthcheck.py
python3 numtest.py bothfast
python3 combinedcheck.py
python3 combinedempty.py
python3 arraytest.py bothfast
