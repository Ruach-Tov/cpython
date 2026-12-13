set -eu
export PYTHONPATH="$PWD/..:$PYTHONPATH"
for sweep in 0 1; do
    cpus="1 2 3 4 5"
    if test "$sweep" = 1; then cpus="5 4 3 2 1"; fi
    for cpu in $cpus; do
        "$W" compare.py "$cpu" "$sweep" > "cpu-$cpu.csv"
    done
    awk 'FNR==1 && NR!=1 {next} {print}' cpu-[1-5].csv > "times-$sweep.csv"
    "$W" compare.py < "times-$sweep.csv" > "summary-$sweep.csv"
done
