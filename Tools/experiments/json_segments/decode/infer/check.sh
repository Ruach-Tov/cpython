set -eu
export PYTHONPATH="$PWD/cached:$PWD/../reduce:$PWD/../project"
for test in verify.py ../reduce/verify.py ../project/verify.py ../keys/verify.py; do
    "$W" -X dev "$test" cached
done
"$W" -m unittest test.test_json
