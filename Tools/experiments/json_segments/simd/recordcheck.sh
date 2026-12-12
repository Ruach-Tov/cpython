set -eu
for name in leaf leafsimd early dictleaf; do
    sed "s@\./nested.so@./$name.so@g" nestedtest.py > recordnested.py
    sed "s/'emptyfast'/'$name'/g" emptycheck.py > recordempty.py
    PYTHONMALLOC=debug python3 recordnested.py
    PYTHONMALLOC=debug python3 recordempty.py
    python3 arraytest.py "$name"
done
python3 numtest.py early leafsimd dictleaf
