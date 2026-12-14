set -eu
tree=$(dirname "$W")
dest=${DEST:-shared}
mkdir -p "$dest"
cp ../infer/scanner.c scanner.c
patch -s scanner.c <json.patch
for unit in scanner formats; do
    name=_weave_formats
    if test "$unit" = scanner; then name=_json; fi
    cc -O2 -Wall -Werror -shared -fPIC -DKEY_MODE=5 -I../infer -I"$tree" \
        -I"$tree/Include" -I"$tree/Include/internal" -I"$tree/Modules" \
        ${EXTRA_FLAGS:-} "$unit.c" -o "$dest/$name.so"
done
