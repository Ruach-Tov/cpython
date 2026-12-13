set -eu
for v in base fused; do
    VARIANT=$v PYTHONPATH="$PWD/$v:$PYTHONPATH" "$W" -X dev verify.py > "$v/digest"
done
cmp base/digest fused/digest
cat fused/digest
PYTHONPATH="$PWD/fused:$PYTHONPATH" "$W" -m unittest test.test_json
