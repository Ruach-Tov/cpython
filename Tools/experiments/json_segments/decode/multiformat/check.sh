set -eu
export PYTHONPATH="$PWD/shared:$PWD/../infer:$PWD/../reduce:$PWD/../project"
"$W" -X dev verify.py shared
(cd ../infer && "$W" -X dev verify.py ../multiformat/shared)
for test in ../reduce/verify.py ../project/verify.py ../keys/verify.py; do
    "$W" -X dev "$test" shared
done
"$W" -m unittest test.test_json test.test_csv test.test_xml_etree test.test_xml_etree_c
