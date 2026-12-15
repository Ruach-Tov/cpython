set -eu
dest=${DEST:-radix}
tree=$(dirname "$W")
mkdir -p "$dest"
for f in native_decimal.c numeric_plan.py verify_decimal.py; do
    cp "$f" "$dest/"
done
patch -s -d "$dest" -p0 <scaled_ratio.patch
if [[ ${PROGRESSIVE:-0} == 1 ]]; then
    patch -s -d "$dest" -p0 <progressive_ratio.patch
    if [[ ${GRAPH:-0} == 1 ]]; then
        patch -s -d "$dest" -p0 <graph.patch
    fi
    if [[ ${ALGEBRA:-0} == 1 ]]; then
        patch -s -d "$dest" -p0 <algebra.patch
    fi
fi
cc -O2 -Wall -Werror -shared -fPIC -I. -I"$tree" -I"$tree/Include" \
    ${EXTRA_FLAGS:-} "$dest/native_decimal.c" -o "$dest/_weave_decimal.so"
