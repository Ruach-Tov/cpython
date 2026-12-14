set -eu
corpus=$(mktemp)
cases=$(mktemp)
trap 'rm -f "$corpus" "$cases"' EXIT
python3 -I ../continuations/oracle.py >"$corpus"
python3 -I reference.py >"$cases"
variant() {
    export DEST="$1"
    . ./env.sh
    "$W" -P -X dev verify_output.py <"$cases"
    (cd ../continuations && "$W" -P -X dev verify.py <"$corpus")
    "$W" -P -X dev ../decision/verify_decision.py "$1"
    "$W" -P -X dev ../unified/verify_shared.py "$1"
    (cd ../conditional && "$W" -P -X dev verify_filter.py "$OLDPWD/$1")
}
variant opt
(cd .. && "$W" -P -X dev verify.py events/opt)
"$W" -P -m unittest test.test_json test.test_csv test.test_xml_etree test.test_xml_etree_c
DEST=sanitized EXTRA_FLAGS="-O1 -g -fsanitize=address,undefined" sh build.sh
export ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1
export LD_PRELOAD=$(cc -print-file-name=libasan.so)
variant sanitized
