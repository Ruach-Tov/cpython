set -eu
for variant in ../fused predict few trie hash hybrid adaptive; do
    PYTHONPATH="$PWD/$variant" "$W" -X dev verify.py "$variant" >"$variant/check.digest"
    cmp ../fused/check.digest "$variant/check.digest"
    if test "$variant" != ../fused; then
        PYTHONPATH="$PWD/$variant" "$W" -m unittest test.test_json
    fi
done
cat hybrid/check.digest
