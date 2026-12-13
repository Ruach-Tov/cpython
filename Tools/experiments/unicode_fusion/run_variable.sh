set -eu
export MALLOC_MMAP_THRESHOLD_=16777216 MALLOC_TRIM_THRESHOLD_=-1
python3 bench_variable.py 0 mask libc vector >variable_memory.csv
for i in 1 2 3 4 5; do
    taskset -c "$i" python3 bench_variable.py "$i" mask libc vector >"variable_$i.csv"
done
python3 summarize_variable.py variable_?.csv >variable_summary.csv
