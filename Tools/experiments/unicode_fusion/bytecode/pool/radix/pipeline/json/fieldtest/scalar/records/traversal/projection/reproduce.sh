set -eu
: "${TREE:?}" "${STOCK:?}" "${LAZY:?}" "${FIELD:?}" "${MULTI:?}"
export TREE STOCK LAZY FIELD MULTI
ln -s "$FIELD/scalar" SC
ln -s "$FIELD/scalar/records/traversal" TR
ln -s TR/auto previous
ln -s "$FIELD/deps" deps
for f in inject.py scalar.h verify.py api.py; do ln -s SC/$f; done
for f in patch.py plan.h records.h emit.h layout.py check.py; do ln -s TR/$f; done
bash build.sh
bash test.sh
bash sanitize.sh
bash validate.sh
for seed in 782 318; do python3 run.py bench $seed 12 >$seed.csv; done
python3 report.py
PYTHONHASHSEED=1 "$STOCK" memory.py >stock.mem
PYTHONHASHSEED=1 previous/python memory.py >previous.mem
PYTHONHASHSEED=1 auto/python memory.py >auto.mem
taskset -c 7 auto/python compile_cost.py >compile.txt
