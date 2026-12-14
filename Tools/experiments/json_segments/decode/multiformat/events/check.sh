set -eu
check_variant() {
    export PYTHONPATH="$PWD/$1:$PWD:$PWD/../shared:$PWD/.."
    "$W" -P -X dev ../depth/verify_depth.py "$1"
    "$W" -P -X dev ../attributes/verify_attributes.py "$1"
    "$W" -P -X dev ../text/verify_text.py "$1"
    "$W" -P -X dev ../names/verify_names.py "$1"
    "$W" -P -X dev verify_events.py "$1"
    (cd .. && "$W" -P -X dev verify.py "events/$1")
}
check_variant opt
"$W" -P -m unittest test.test_xml_etree test.test_xml_etree_c
DEST=sanitized EXTRA_FLAGS="-O1 -g -fsanitize=address,undefined" sh build.sh
export ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1
export LD_PRELOAD=$(cc -print-file-name=libasan.so)
check_variant sanitized
