# Build the optional Core backend for the in-tree GIL interpreter.
# From the fork root after make. Supply a new directory for out-of-tree tests.
set -eu
root=$(cd "$(dirname "$0")/../../.." && pwd)
tree=$root
W="$root/python"
if (( $# > 1 )); then
    echo "usage: bash $0 [new-output-directory]" >&2
    exit 2
elif (( $# )); then
    mkdir "$1"
    out=$(cd "$1" && pwd)
else
    out="$root/$(cat "$root/pybuilddir.txt")"
    test -d "$out"
fi
if [[ -e "$out/_weave_core" || -L "$out/_weave_core" ]]; then
    echo "Refusing to replace $out/_weave_core. Move it aside to rebuild." >&2
    exit 1
fi
cd "$root/Tools/experiments/weave_core"
"$W" -I -S -c 'import sys, sysconfig
if sys.version_info[:2] != (3, 16) or sysconfig.get_config_var("Py_GIL_DISABLED"):
    sys.exit("Weave Core requires the GIL build of this 3.16 fork")'
scratch=$(mktemp -d "$out/.weave-XXXXXXXX")
trap 'rm -rf "$scratch"' EXIT
pkg="$scratch/_weave_core"
mkdir "$pkg"
touch "$pkg/__init__.py"
cp backend/*.py weave.py field_demand.py prover.py numeric_plan.py "$pkg/"
# Only the two CPython translation units need overlays. No historical
# experiment patches, source tree edits or replacement stdlib modules.
patch --batch --fuzz=0 -o "$scratch/scanner.c" "$tree/Modules/_json.c" <backend/scanner.diff
patch --batch --fuzz=0 -o "$scratch/parser.c" "$tree/Modules/_elementtree.c" <backend/parser.diff
m=../json_segments/decode/multiformat
flags=(-O2 -Wall -Werror -fPIC -shared -Ibackend -I. -I"$scratch"
       -I"$m" -I"$m/events" -I"$m/text"
       -I"$tree" -I"$tree/Include" -I"$tree/Include/internal" -I"$tree/Modules")
cc "${flags[@]}" -DKEY_MODE=5 backend/core.c -o "$pkg/_unified.so"
cc "${flags[@]}" -I"$tree/Modules/expat" "$scratch/parser.c" -o "$pkg/_xml.so"
if cc -dM -E - </dev/null | grep -q __SIZEOF_INT128__; then
    cc "${flags[@]}" native_decimal.c -o "$pkg/_weave_decimal.so"
fi
mv -T "$pkg" "$out/_weave_core"
