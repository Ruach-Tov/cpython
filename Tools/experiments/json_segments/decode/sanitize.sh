set -eu
tree=$(dirname "$W")
mkdir -p sanitized
cc -O1 -g -fPIC -shared -fsanitize=address,undefined -I"$tree" -I"$tree/Include" \
   -I"$tree/Include/internal" -I"$tree/Modules" fused/_json.c -o sanitized/_json.so
VARIANT=sanitized PYTHONPATH="$PWD/sanitized:$PYTHONPATH" \
    ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1 \
    LD_PRELOAD=$(cc -print-file-name=libasan.so) "$W" -X dev verify.py >sanitized/digest
cmp base/digest sanitized/digest
