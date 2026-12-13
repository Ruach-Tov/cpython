set -eu
tree=$(dirname "$W")
mkdir -p project
cp ../keys/scanner.c scanner.c
patch -s scanner.c <project.patch
cc -O2 -Wall -Werror -shared -fPIC -DKEY_MODE=5 -I../keys -I"$tree" \
    -I"$tree/Include" -I"$tree/Include/internal" -I"$tree/Modules" \
    ${EXTRA_FLAGS:-} scanner.c -o project/_json.so
