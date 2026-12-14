set -eu
. ./env.sh
for seed in 31 79; do
    "$W" -c 'import bench_shared as b, sys
all_cases = b.cases
b.cases = lambda: (case for case in all_cases() if "csv" in case[0])
b.run(int(sys.argv[1]))' "$seed" >"csv-$seed.csv"
    "$W" bench_shared.py <"csv-$seed.csv" >"dense-$seed.csv"
done
