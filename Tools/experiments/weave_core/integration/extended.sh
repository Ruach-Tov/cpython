# Called by audit.py with a staged private directory and a built interpreter.
set -eu
tree=$(dirname "$W")
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
cp ./*.py ./*.patch ./*.c ./*.h ./build*.sh "$scratch/"
cd "$scratch"
export PYTHONPATH="$1:$PWD"
unset DEST PROGRESSIVE GRAPH ALGEBRA EXTRA_FLAGS
DEST=progressive PROGRESSIVE=1 bash build_ratio.sh
DEST=algebra_native PROGRESSIVE=1 ALGEBRA=1 bash build_ratio.sh
DEST=graph_native PROGRESSIVE=1 GRAPH=1 bash build_ratio.sh
DEST=. bash build_numeric_guard.sh
DEST=. bash build_adaptive.sh
for name in affine_scan prefix; do
    cc -O2 -shared -fPIC -I"$tree" -I"$tree/Include" "$name.c" -o "_$name.so"
done
for test in check_recurrence check_final check_tiers check_persistence; do
    echo "$test"
    "$W" -P "$test.py"
done
