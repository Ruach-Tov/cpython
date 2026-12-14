set -eu
export PYTHONPATH="$PWD/../events/opt:$PWD/../events:$PWD/../shared:$PWD/..:$PWD/../.." PYTHONHASHSEED=1 WEAVE_MODE=indexed
cc -O2 -fPIC -shared ../profile/sample.c -o sample.so
sed "s/for label,fn in .*/for label,fn in [('events',run)]:/;s/process_time()+4/process_time()+8/" ../profile/sample.py >sample.py
taskset -c 2 "$W" sample.py >samples.csv
