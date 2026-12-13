set -eu
export PYTHONHASHSEED=1
for i in 1 2 3 4 5 6 7; do
    taskset -c "$i" python3 cave_speedrun.py --seed "$i" >"cave_$i.csv"
done
python3 summarize_cave.py cave_?.csv >cave_summary.csv
