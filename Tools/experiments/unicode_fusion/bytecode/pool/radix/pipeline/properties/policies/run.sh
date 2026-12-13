# Run from properties/policies with the ensemble and _requests on PYTHONPATH.
set -eu
tree=$(dirname "$W")
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cc -O2 -fPIC -shared -I"$tree" -I"$tree/Include" \
   "$BLIND/markupsafe/_speedups.c" -o "$tmp/_speedups.so"
export PYTHONPATH="$tmp:$PWD/..:$PYTHONPATH"
here=$PWD
for sweep in . repeat; do
    modes="pure native bound"
    cpus="1 2 3 4 5"
    if test "$sweep" = repeat; then
        modes="bound native pure"
        cpus="5 4 3 2 1"
    fi
    for mode in $modes; do
        mkdir -p "$sweep/$mode"
        (
            cd "$sweep/$mode"
            for cpu in $cpus; do
                "$W" "$here/bench.py" "$cpu" "$mode" > "cpu-$cpu.csv"
            done
            "$W" "$here/bench.py" > summary.csv
        )
    done
done
"$W" collect.py
