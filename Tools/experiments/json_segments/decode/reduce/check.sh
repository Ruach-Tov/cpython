set -eu
export PYTHONPATH="$PWD/native"
for test in verify.py ../project/verify.py ../keys/verify.py; do
    "$W" -X dev "$test" native
done
"$W" -m unittest test.test_json
