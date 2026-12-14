set -eu
tree=$(dirname "$W")
mkdir -p sanitized
cc -O1 -g -fsanitize=address,undefined -Wall -Werror -shared -fPIC \
    -DKEY_MODE=5 -I../keys -I"$tree" -I"$tree/Include" \
    -I"$tree/Include/internal" -I"$tree/Modules" scanner.c -o sanitized/_json.so
for test in verify.py ../reduce/verify.py ../project/verify.py ../keys/verify.py; do
    ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1 \
        LD_PRELOAD=$(cc -print-file-name=libasan.so) PYTHONPATH="$PWD/sanitized:$PWD/../reduce:$PWD/../project" \
        "$W" -X dev "$test" sanitized
done
