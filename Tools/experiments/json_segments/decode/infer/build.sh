set -eu
tree=$(dirname "$W")
mkdir -p cached
cp ../reduce/scanner.c scanner.c
cp ../keys/keys.h .
patch -s -p1 <decision.patch
cc -O2 -Wall -Werror -shared -fPIC -DKEY_MODE=5 -I../keys -I"$tree" \
    -I"$tree/Include" -I"$tree/Include/internal" -I"$tree/Modules" \
    ${EXTRA_FLAGS:-} scanner.c -o cached/_json.so
