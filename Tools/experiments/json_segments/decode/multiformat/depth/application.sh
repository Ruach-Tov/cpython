set -eu
export PYTHONPATH="$PWD/../shared:$PWD/..:$PWD/../.." PYTHONHASHSEED=1 WEAVE_MODE=indexed
for cpu in 1 2 3 4 5; do
    "$W" application.py "$cpu" >"program-cpu-$cpu.csv"
done
awk 'FNR==1 && NR!=1 {next} {print}' program-cpu-[1-5].csv >program-times.csv
"$W" application.py <program-times.csv >program-summary.csv
