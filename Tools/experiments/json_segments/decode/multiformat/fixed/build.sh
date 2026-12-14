set -eu
if test "${1:-}" = portable; then dest=${DEST:-portable}; else dest=${DEST:-opt}; fi
mkdir -p "$dest"
cp ../fusion/matrix.h ../fusion/portable.c ../fusion/arrays.py ../fusion/precision.py .
case ${VARIANT:-cursor} in
    initial) ;;
    guard|cursor) patch -s -p1 <fixed.patch ;;
    *) echo "unknown variant" >&2; exit 1 ;;
esac
cp ../output/machine.h .
# Specialize the existing CSV traversal for the numeric sink.
cp ../output/csv_output.h csv_matrix.h
patch -s -p1 <../arrays/csv.patch
sed -i "s/Py_DECREF(out.buffer);/discard_matrix(\\&out);/" csv_matrix.h
if test "${VARIANT:-cursor}" = cursor; then patch -s -p1 <cursor.patch; fi
if test "${1:-}" = portable; then
    sed '/Only the XML binding/,$d; /#include "text_sink.h"/d; /#include "event_sink.h"/d' \
        ../output/unified.c >compiler.h
    sed -i '/^finish_row_sums(/,$d' machine.h
    sed -i '$d' machine.h
    cc -O2 -ffp-contract=off -Wall -Werror -fPIC -shared -I.. $(python3-config --includes) \
        ${EXTRA_FLAGS:-} portable.c -o "$dest/_unified.so" -lm
    exit
fi
tree=$(dirname "$W")
cp ../output/scanner.c .
patch -s -p1 <../arrays/arrays.patch
patch -s -p1 <../fusion/fusion.patch
cc -O2 -ffp-contract=off -Wall -Werror -fPIC -shared -I.. -I../output -I../events -I../text \
   -DKEY_MODE=5 -I../../infer -I"$tree" -I"$tree/Include" \
   -I"$tree/Include/internal" -I"$tree/Modules" ${EXTRA_FLAGS:-} scanner.c -o "$dest/_json.so" -lm
