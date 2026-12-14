# Linux x86-64 with FMA, GCC, binutils, CPUs 1..5 and Python + NumPy.
set -eu
export OPENBLAS_NUM_THREADS=1
mkdir -p v1
(cd ../arrays && cc -O2 -g -fPIC -shared -I.. $(python3-config --includes) \
    portable.c -o ../fixed/v1/_unified.so)
for variant in initial guard cursor; do
    VARIANT=$variant DEST=$variant EXTRA_FLAGS='-mfma -g' sh build.sh portable
done
cc -O2 -fPIC -shared ../profile/sample.c -o sample.so
PYTHONPATH=initial:.:../output python3 -P sample_fixed.py initial >initial.csv
PYTHONPATH=v1:../arrays:../output python3 -P sample_fixed.py v1 >v1.csv
python3 compare.py fixed 41 v1 initial >baseline.csv 2>base-summary.csv
python3 compare.py fixed 71 v1 initial guard >guard-times.csv 2>guard-summary.csv
python3 compare.py fixed 79 guard cursor >cursor-times.csv 2>cursor-summary.csv
python3 compare.py full 137 v1 initial cursor >full-times.csv 2>full-summary.csv
PYTHONPATH=cursor:.:../output python3 -P sample_fixed.py cursor >cursor.csv
python3 compare.py fixed 83 v1 initial guard cursor >repeat-times.csv 2>repeat-summary.csv
