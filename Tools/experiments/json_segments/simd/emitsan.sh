set -eu
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp emitbuild.py emit8.c bothfast.c vecrun.h decimal_c.c decimalpowers.inc numeric*.h regpack.o vectorwidth.c numtest.py nestedtest.py arraytest.py emptycheck.py emptybench.py check.py firstbench.py bench_escape.py elbows.py firstsweep.so cdecimal.so emitcheck.py "$work/"
cd "$work"
python3 emitbuild.py --sanitize
sed 's@\./nested.so@./realize.so@g' nestedtest.py > combinedcheck.py
sed "s/'emptyfast'/'realize'/g" emptycheck.py > combinedempty.py
export ASAN_OPTIONS=detect_leaks=0
export LD_PRELOAD=$(gcc -print-file-name=libasan.so)
export PYTHONMALLOC=malloc
python3 emitcheck.py
python3 numtest.py realize
python3 combinedcheck.py
python3 combinedempty.py
python3 arraytest.py realize
