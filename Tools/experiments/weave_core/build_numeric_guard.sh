set -eu
tree=$(dirname "$W")
dest=${DEST:-clean}
mkdir -p "$dest"
cc -O2 -Wall -Werror -shared -fPIC -I"$tree" -I"$tree/Include" \
    ${EXTRA_FLAGS:-} numeric_guard.c -o "$dest/_numeric_guard.so"
