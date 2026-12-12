set -eu
PYTHONMALLOC=debug python3 numtest.py
python3 arraytest.py combinednum
python3 fuzz_escape.py ./combinednum.so --count 500
sed 's@\./scalar.so@./combinednum.so@g' scalartest.py > numscalarcheck.py
sed 's@\./nested.so@./combinednum.so@g' nestedtest.py > numnestedcheck.py
python3 numscalarcheck.py
python3 numnestedcheck.py
