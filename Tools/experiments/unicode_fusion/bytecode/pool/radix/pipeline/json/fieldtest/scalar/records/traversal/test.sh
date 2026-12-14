set -eu
auto/python -I -S "$FIELD/smoke.py"
for test in layout check api verify;do
    "$STOCK" -I -S "$test.py" >"$test.stock"
    auto/python -I -S "$test.py" >"$test.candidate"
    cmp "$test.stock" "$test.candidate"
done
auto/python -I -m unittest test.test_json test.test_csv test.test_tomllib
