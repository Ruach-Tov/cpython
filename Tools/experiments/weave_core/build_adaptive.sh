set -eu
tree=$(dirname "$W")
dest=${DEST:-clean}
mkdir -p "$dest"
patch -s -o "$dest/adaptive.c" graph_native/native_decimal.c < adaptive.patch
cc -O2 -Wall -Werror -shared -fPIC -I. -I"$tree" -I"$tree/Include" \
    ${EXTRA_FLAGS:-} "$dest/adaptive.c" -o "$dest/_numeric_adaptive.so"
