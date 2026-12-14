set -eu
. ./env.sh
"$W" -P -X dev verify.py opt
export DEST=sanitized EXTRA_FLAGS="-O1 -g -fsanitize=address,undefined"
sh build.sh
. ./env.sh
export ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1
LD_PRELOAD=$(cc -print-file-name=libasan.so) "$W" -P -X dev verify.py sanitized
