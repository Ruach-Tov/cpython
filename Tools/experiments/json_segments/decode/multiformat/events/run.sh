set -eu
export PYTHONPATH="$PWD/opt:$PWD:$PWD/../shared:$PWD/..:$PWD/../.." PYTHONHASHSEED=1 WEAVE_MODE=indexed
for seed in 31 79; do
    "$W" bench_events.py "$seed" >"times-$seed.csv"
    "$W" bench_events.py <"times-$seed.csv" >"summary-$seed.csv"
done
