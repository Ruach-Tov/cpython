set -eu
export PYTHONPATH="$(dirname "$PWD")" PYTHONHASHSEED=1 WEAVE_MODE=indexed
for cpu in 1 2 3 4 5; do
    "$W" measure.py "$cpu" >"cpu-$cpu.csv"
done
awk 'FNR==1 && NR!=1 {next} {print}' cpu-[1-5].csv >times.csv
"$W" measure.py <times.csv >summary.csv
REFERENCE=previous "$W" measure.py <times.csv >vs-previous.csv
REFERENCE=plain "$W" measure.py <times.csv >vs-plain.csv
