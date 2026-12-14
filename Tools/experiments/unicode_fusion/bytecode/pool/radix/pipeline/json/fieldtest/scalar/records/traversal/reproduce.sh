set -eu
: "${TREE:?}" "${STOCK:?}" "${LAZY:?}" "${FIELD:?}"
export TREE STOCK LAZY FIELD
ln -s "$FIELD/scalar" SC
ln -s SC/records/auto previous
ln -s "$FIELD/deps" deps
ln -s "$LAZY/sample.so" sample.so
for f in scalar.h inject.py verify.py api.py star.py; do ln -s SC/$f; done
cp SC/run.py .
bash build.sh
bash test.sh
bash sanitize.sh
for seed in 782 318; do python3 run.py bench $seed 12 >$seed.csv; done
for seed in 991 792; do python3 run.py repeat $seed 24 >$seed.csv; done
python3 report.py
bash counter.sh
auto/python -I boundary.py
auto/ubsan -I -X dev boundary.py
auto/counted -I boundary.py count
export PYTHONHASHSEED=1 PYTHONPATH=$PWD/deps
auto/counted counter.py >counts.csv
for p in previous auto; do
    "$p/python" memory.py >"$p.mem"
    sed "s/^/$p /" "$p.mem"
done >memory.txt
bash profiles.sh >star.txt
