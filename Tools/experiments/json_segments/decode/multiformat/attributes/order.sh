set -eu
export PYTHONPATH="$PWD/../shared:$PWD/..:$PWD/../.." PYTHONHASHSEED=1 WEAVE_MODE=indexed
for cpu in 1 2 3 4 5; do
    "$W" order.py "$cpu" >"order-cpu-$cpu.csv"
done
awk 'FNR==1 && NR!=1 {next} {print}' order-cpu-[1-5].csv >order-times.csv
REFERENCE=full "$W" order.py <order-times.csv >order-summary.csv
