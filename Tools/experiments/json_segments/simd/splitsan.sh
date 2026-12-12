set -eu
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp splitbuild.py splitcheck.py emitcheck.py firstvec.c firstvec.h serialverify.py v5io.py streamcheck.py utf8leaf.h utf8check.py check.py realize.c vecrun.h emitrun.h numeric*.h emit8.c vectorwidth.c decimal_c.c decimalpowers.inc regpack.o "$work/"
cd "$work"
inc=$(python3 -c 'import sysconfig;print(sysconfig.get_path("include"))')
gcc -O1 -g -fPIC -fsanitize=address,undefined -fno-sanitize-recover=all -I"$inc" -I"$inc/internal" -c emit8.c
python3 splitbuild.py --sanitize
ASAN_OPTIONS=detect_leaks=0 LD_PRELOAD=$(gcc -print-file-name=libasan.so) PYTHONMALLOC=malloc python3 splitcheck.py
