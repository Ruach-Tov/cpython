set -eu
corpus=$(mktemp)
old=$(mktemp)
trap 'rm -f "$corpus" "$old"' EXIT
python3 -I ../arrays/oracle.py >"$old"
python3 -I ../fusion/oracle.py <"$old" >"$corpus"
python3 -I ../output/reference.py >"$old"
DEST=portable sh build.sh portable
PYTHONPATH=portable:.:../output python3 -P ../fusion/verify_arrays.py portable <"$corpus"
PYTHONPATH=portable:.:../output python3 -P ../fusion/verify_fusion.py portable
PYTHONPATH=portable:.:../output python3 -P verify_midpoint.py portable
variant() {
    export DEST="$1"
    . ./env.sh
    "$W" -P -X dev ../fusion/verify_arrays.py "$DEST" <"$corpus"
    "$W" -P -X dev ../fusion/verify_fusion.py "$DEST"
    "$W" -P -X dev verify_midpoint.py "$DEST"
    "$W" -P -X dev ../output/verify_output.py <"$old"
}
sh build.sh
variant opt
"$W" -P -m unittest test.test_json test.test_csv test.test_array
DEST=sanitized EXTRA_FLAGS="-O1 -g -fsanitize=address,undefined" sh build.sh
export ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1
export LD_PRELOAD=$(cc -print-file-name=libasan.so)
variant sanitized
