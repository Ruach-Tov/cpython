set -eu
for sweep in 0 1; do
    cpus="1 2 3 4 5"
    if test "$sweep" = 1; then cpus="5 4 3 2 1"; fi
    for cpu in $cpus; do
        "$W" dispatch.py "$cpu" "$sweep" > "adapt-cpu-$cpu.csv"
    done
    awk 'FNR==1 && NR!=1 {next} {print}' adapt-cpu-[1-5].csv > "adapt-times-$sweep.csv"
    "$W" dispatch.py < "adapt-times-$sweep.csv" > "adapt-summary-$sweep.csv"
done
