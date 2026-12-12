set -eu
for rep in 1 2; do
    if [ "$rep" = 1 ]; then cpus="8 2 7"; pairs="VL VE LE"; else cpus="7 8 2"; pairs="LE VE VL"; fi
    for cpu in $cpus; do
        for pair in $pairs; do
            taskset -c "$cpu" python3 gridbench.py "$pair" "$rep" > "grid-$pair-$rep-$cpu.csv"
        done
    done
done
