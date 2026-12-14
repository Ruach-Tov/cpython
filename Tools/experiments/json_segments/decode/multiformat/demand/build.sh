set -eu
tree=$(dirname "$W")
dest=${DEST:-opt}
mkdir -p "$dest"
cc -O2 -fPIC -Wall -Werror -shared -I.. -I../events -I../text \
    -I"$tree" -I"$tree/Include" ${EXTRA_FLAGS:-} demand.c -o "$dest/_demand.so"
