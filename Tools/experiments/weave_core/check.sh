set -eu
m=../json_segments/decode/multiformat
export PYTHONPATH=$PWD/clean PYTHONHASHSEED=1
"$W" -X dev verify.py
"$W" -X dev verify_progress.py
"$W" -X dev verify_prover.py
"$W" -X dev verify_validation.py
"$W" -X dev verify_decimal.py
"$W" -X dev verify_numeric.py
python3 -I "$m/output/reference.py" >clean/text.oracle
python3 -I "$m/arrays/oracle.py" >clean/array.oracle
"$W" -P -X dev "$m/output/verify_output.py" <clean/text.oracle
"$W" -P -X dev "$m/arrays/verify_arrays.py" clean <clean/array.oracle
"$W" -m unittest test.test_json test.test_csv test.test_xml_etree test.test_xml_etree_c
unset PYTHONPATH
DEST=audit EXTRA_FLAGS="-DWEAVE_AUDIT" bash build.sh
PYTHONPATH=$PWD/audit "$W" -X dev verify_progress.py
PYTHONPATH=$PWD/audit "$W" -X dev verify_validation.py
PYTHONPATH=$PWD/audit "$W" -X dev verify_decimal.py
DEST=sanitized EXTRA_FLAGS="-O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all" bash build.sh
export PYTHONPATH=$PWD/sanitized ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1
export LD_PRELOAD=$(cc -print-file-name=libasan.so)
"$W" -X dev verify.py
"$W" -X dev verify_progress.py
"$W" -X dev verify_prover.py
"$W" -X dev verify_validation.py
"$W" -X dev verify_decimal.py
