set -eu
export DEST=count EXTRA_FLAGS=-DDEMAND_COUNTS
sh build.sh
. ./env.sh
"$W" counts.py >counts.csv
