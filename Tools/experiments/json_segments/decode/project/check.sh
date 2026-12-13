set -eu
export PYTHONPATH="$PWD/project"
"$W" -X dev verify.py project
"$W" -X dev ../keys/verify.py project
"$W" -m unittest test.test_json
