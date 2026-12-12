set -eu
for name in alignline0 alignhalf0 alignall640; do
    sed "s@\./nested.so@./$name.so@g" nestedtest.py > alignnested.py
    sed "s/'emptyfast'/'$name'/g" emptycheck.py > alignempty.py
    PYTHONMALLOC=debug python3 alignnested.py
    PYTHONMALLOC=debug python3 alignempty.py
    python3 arraytest.py "$name"
done
python3 numtest.py alignline0 alignhalf0 alignall640
