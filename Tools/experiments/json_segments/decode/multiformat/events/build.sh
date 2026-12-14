set -eu
tree=$(dirname "$W")
dest=${DEST:-opt}
mkdir -p "$dest"
cp ../names/parser.c .
cp ../names/formats.c .
cp ../names/weave.py .
patch -s -p1 <events.patch
for unit in parser formats; do
    name=_elementtree
    if test "$unit" = formats; then name=_weave_formats; fi
    cc -O2 -fPIC -Wall -Werror -shared -I.. -I../text -I"$tree" -I"$tree/Include" \
       -I"$tree/Include/internal" -I"$tree/Modules" -I"$tree/Modules/expat" \
       ${EXTRA_FLAGS:-} "$unit.c" -o "$dest/$name.so"
done
