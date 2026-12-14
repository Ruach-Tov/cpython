set -eu
tree=$(dirname "$W")
dest=${DEST:-opt}
mkdir -p "$dest"
cp ../scanner.c .
patch -s -p1 <scanner.patch
for unit in unified scanner; do
    name=_unified
    if test "$unit" = scanner; then name=_json; fi
    cc -O2 -fPIC -Wall -Werror -shared -I.. -I../events -I../text -DKEY_MODE=5 \
        -I../../infer -I"$tree" -I"$tree/Include" -I"$tree/Include/internal" \
        -I"$tree/Modules" ${EXTRA_FLAGS:-} "$unit.c" -o "$dest/$name.so"
done
