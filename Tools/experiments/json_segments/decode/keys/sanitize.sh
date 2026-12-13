set -eu
mkdir -p sanitized
cp keys.h keys.patch verify.py sanitized/
sed 's|../fused/|../../fused/|' build.sh >sanitized/build.sh
cd sanitized
EXTRA_FLAGS='-O1 -g -fsanitize=address,undefined' sh build.sh
for v in predict few trie hash hybrid adaptive; do
    ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1 \
        LD_PRELOAD=$(cc -print-file-name=libasan.so) PYTHONPATH="$PWD/$v" \
        "$W" -X dev verify.py "$v" >"$v/digest"
    cmp ../../fused/check.digest "$v/digest"
done
