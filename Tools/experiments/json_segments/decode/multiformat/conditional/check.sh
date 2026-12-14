set -eu
. ./env.sh
"$W" -P -X dev ../unified/verify_shared.py opt
"$W" -P -X dev verify_filter.py opt
(cd .. && "$W" -P -X dev verify.py events/opt)
"$W" -P -m unittest test.test_json test.test_csv test.test_xml_etree test.test_xml_etree_c
export DEST=sanitized EXTRA_FLAGS="-O1 -g -fsanitize=address,undefined"
sh build.sh
. ./env.sh
export ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1
LD_PRELOAD=$(cc -print-file-name=libasan.so) "$W" -P -X dev ../unified/verify_shared.py sanitized
LD_PRELOAD=$(cc -print-file-name=libasan.so) "$W" -P -X dev verify_filter.py sanitized
