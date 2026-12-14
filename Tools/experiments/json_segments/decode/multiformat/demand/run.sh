set -eu
. ./env.sh
for seed in 31 79; do
    "$W" bench_demand.py "$seed" >"times-$seed.csv"
    "$W" bench_demand.py <"times-$seed.csv" >"summary-$seed.csv"
done
"$W" application.py >application.csv
