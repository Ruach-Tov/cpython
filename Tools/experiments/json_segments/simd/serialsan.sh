set -eu
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp serialbuild.py firstbuild.py serialverify.py serialio.py firstio.py streamvec.h streambuild.py streamio.py streamcheck.py gather.h gatherbuild.py gatherio.py gathercheck.py utf8build.py utf8leaf.h utf8check.py check.py realize.c vecrun.h emitrun.h numeric*.h emit8.c vectorwidth.c decimal_c.c decimalpowers.inc regpack.o "$work/"
cd "$work"
inc=$(python3 -c 'import sysconfig;print(sysconfig.get_path("include"))')
gcc -O1 -g -fPIC -fsanitize=address,undefined -fno-sanitize-recover=all -I"$inc" -I"$inc/internal" -c emit8.c
python3 utf8build.py --sanitize
python3 gatherbuild.py --sanitize
python3 serialbuild.py --sanitize
python3 firstbuild.py --sanitize
ASAN_OPTIONS=detect_leaks=0 LD_PRELOAD=$(gcc -print-file-name=libasan.so) PYTHONMALLOC=malloc python3 serialverify.py
