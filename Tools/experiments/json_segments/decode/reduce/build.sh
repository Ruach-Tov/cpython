set -eu
tree=$(dirname "$W")
mkdir -p native
cp ../project/scanner.c scanner.c
patch -s scanner.c <reduce.patch
cc -O2 -Wall -Werror -shared -fPIC -DKEY_MODE=5 -I../keys -I"$tree" \
    -I"$tree/Include" -I"$tree/Include/internal" -I"$tree/Modules" \
    ${EXTRA_FLAGS:-} scanner.c -o native/_json.so
