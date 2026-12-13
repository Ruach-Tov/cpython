set -eu
for variant in split group compact adaptive; do
    src=lanes_$variant
    if [ "${SANITIZE:-0}" = 1 ]; then
        dest=san_$src
        mkdir -p "$dest"
        cp "$src"/*.{c,h,sh} "$dest/"
        (cd "$dest" && bash common.sh "$1")
        (cd "$dest" && ASAN_OPTIONS=detect_leaks=0 LD_PRELOAD=$(gcc -print-file-name=libasan.so) PYTHONMALLOC=malloc PYTHONPATH=.. python3 -c 'import _common;import test_lanes,test_tile,test_batch,test_classes,test_transform,test_native,test_common')
    else
        (cd "$src" && PYTHONMALLOC=debug PYTHONPATH=.. python3 -X dev -c 'import _common;import test_lanes,test_tile,test_batch,test_classes,test_transform,test_native,test_common')
    fi
done
