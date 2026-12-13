set -eu
out=${1:?pass a new results directory}
: "${SHADOW:?path to the shadow Python executable}"
export PYTHONHASHSEED=1
mkdir "$out"
gcc -O2 -Wall -shared -fPIC $(python3-config --includes) ensemble_alloc.c \
    -o "_requests$(python3-config --extension-suffix)"
for group in dev holdout; do
    "$SHADOW" ensemble.py "$group" life >"$out/$group-life.csv"
    for mode in peak memory; do
        python3 ensemble.py "$group" "$mode" >"$out/$group-$mode.csv"
    done
done
for i in 1 2 3 4 5; do
    for group in dev holdout; do
        taskset -c "$i" python3 ensemble.py "$group" time --rounds 5 >"$out/$group-$i.csv"
    done
done
if [ -n "${V5:-}" ]; then
    mkdir "$out/recheck"
    for i in 1 2 3 4 5; do
        taskset -c "$i" python3 ensemble_history.py "$V5" "$i" >"$out/history-$i.csv"
    done
    for i in 1 2 3 4 5; do
        taskset -c "$i" python3 ensemble_history.py "$V5" "$i" json_shared json_distinct \
            >"$out/recheck/history-$i.csv"
    done
    python3 -c 'import sys; from pathlib import Path; from ensemble_report import history; history(Path(sys.argv[1]))' "$out/recheck"
fi
python3 ensemble_report.py "$out"
