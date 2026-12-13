set -eu
for cpu in 1 3 5 2 4; do
    "$W" focus.py "$cpu" > "long-$cpu.csv"
done
awk 'FNR==1 && NR!=1 {next} {print}' long-[1-5].csv > focus-times.csv
"$W" focus.py < focus-times.csv > focus-summary.csv
cat focus-summary.csv
