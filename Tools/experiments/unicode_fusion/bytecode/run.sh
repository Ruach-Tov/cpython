set -eu
here=$(cd "$(dirname "$0")" && pwd)
out=$1
mkdir -p "$out"
export PYTHONHASHSEED=1
run() {
    label=$1
    case "$label" in
        trial) exe=$TRIAL ;;
        fork) exe=$CONTROL ;;
    esac
    PYTHONPYCACHEPREFIX="$out/cache-$label" taskset -c "$2" "$exe" "$here/measure.py" "$3" "$4" >"$out/$label-$5.csv"
}
if [ "${CPU_ONLY:-0}" != 1 ]; then
    for mode in memory peak; do
        for label in trial fork; do run "$label" 1 "$mode" 1 "$mode"; done
    done
    run trial 1 coverage 1 coverage
    mv "$out/trial-coverage.csv" "$out/coverage.csv"
fi
for cpu in 1 2 3 4 5; do
    if [ $((cpu % 2)) = 1 ]; then order='fork trial'; else order='trial fork'; fi
    for label in $order; do run "$label" "$cpu" cpu 5 "$cpu"; done
done
export CACHES="$out"
for cpu in 1 2 3 4 5; do
    taskset -c "$cpu" python3 "$here/paired.py" "$cpu" >"$out/pair-$cpu.csv"
done
python3 "$here/control.py" >"$out/control.csv"
python3 "$here/report.py" "$out"
