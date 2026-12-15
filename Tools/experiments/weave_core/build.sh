set -eu
m=../json_segments/decode/multiformat
tree=$(dirname "$W")
dest=${DEST:-clean}
mkdir -p "$dest"
. ./prepare.sh
patch -s -d "$dest" -p1 <"$m/arrays/csv.patch"
patch -s -d "$dest" -p1 <"$m/arrays/arrays.patch"
sed -i "s/W_ZERO = 6/W_ZERO = 6, W_CHECK = 7/" "$dest/machine.h"
python3 stage.py "$dest/unified.c" "$dest/core.c"
cp "$m/output/output.h" "$m/arrays/matrix.h" "$dest/"
patch -s -d "$dest" -p1 <continuation.patch
patch -s -d "$dest" -p1 <validation.patch
flags=(-O2 -Wall -Werror -fPIC -shared -I. -I"$m" -I"$m/events" -I"$m/text"
       -I"$tree" -I"$tree/Include" -I"$tree/Include/internal" -I"$tree/Modules")
cc "${flags[@]}" -I"$m/output" -I"$m/arrays" -DKEY_MODE=5 \
    ${EXTRA_FLAGS:-} "$dest/core.c" -o "$dest/_unified.so"
ln -sf _unified.so "$dest/_json.so"
cc "${flags[@]}" -I"$tree/Modules/expat" ${EXTRA_FLAGS:-} "$dest/parser.c" -o "$dest/_elementtree.so"
cp "$m/output/transduce.py" "$m/arrays/arrays.py" "$dest/"
if cc -dM -E - </dev/null | grep -q __SIZEOF_INT128__; then
    cc "${flags[@]}" ${EXTRA_FLAGS:-} native_decimal.c -o "$dest/_weave_decimal.so"
else
    rm -f "$dest/_weave_decimal.so"
fi
