set -eu
export PYTHONPATH="$PWD/../shared:$PWD/..:$PWD/../.." PYTHONHASHSEED=1 WEAVE_MODE=indexed
cc -O2 -fPIC -shared sample.c -o sample.so
taskset -c 2 "$W" sample.py >samples.csv
"$W" make_variants.py
"$W" stages.py >stages.csv
"$W" stages.py report <stages.csv >summary.csv
"$W" stages.py confirm >confirm.csv
"$W" stages.py report <confirm.csv >repeat.csv
sh check.sh
