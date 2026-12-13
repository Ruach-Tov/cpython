set -eu
here=$PWD
sweep() (
    dir=$1
    mode=$2
    shift 2
    mkdir -p "$dir"
    cd "$dir"
    for cpu in "$@"; do
        "$W" "$here/bench.py" "$cpu" "$mode" > "cpu-$cpu.csv"
    done
    awk 'FNR==1 && NR!=1 {next} {print}' cpu-[1-5].csv > timings.csv
    "$W" "$here/bench.py" <timings.csv >summary.csv
)
if test "$#" = 0; then
    sweep first eager 1 2 3 4 5
fi
sweep previous previous 1 2 3 4 5
sweep repeat eager 5 4 3 2 1
sweep reverse previous 5 4 3 2 1
"$W" medians.py >medians.csv
