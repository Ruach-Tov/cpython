set -eu
DEST=sanitized EXTRA_FLAGS="-O1 -g -fsanitize=address,undefined" sh build.sh
for test in verify.py ../reduce/verify.py ../project/verify.py ../keys/verify.py; do
    ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1 \
        LD_PRELOAD=$(cc -print-file-name=libasan.so) PYTHONPATH="$PWD/sanitized" \
        "$W" -X dev "$test" sanitized
done
