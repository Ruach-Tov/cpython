set -eu
export TEST_CUTOFF=1
export PYTHONPATH="$(dirname "$PWD")" PYTHONHASHSEED=1 WEAVE_MODE=indexed
for cpu in 1 2 3 4 5; do
    "$W" measure.py "$cpu" >"cut-$cpu.csv"
done
awk 'FNR==1 && NR!=1 {next} {print}' cut-[1-5].csv >cutoff.csv
"$W" measure.py <cutoff.csv >cut-summary.csv
REFERENCE=base "$W" measure.py <cutoff.csv >base-summary.csv
