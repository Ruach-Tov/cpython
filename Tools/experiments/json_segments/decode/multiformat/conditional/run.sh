set -eu
. ./env.sh
for seed in 31 79; do
    "$W" bench_filter.py "$seed" >"times-$seed.csv"
    "$W" bench_filter.py <"times-$seed.csv" >"summary-$seed.csv"
done
