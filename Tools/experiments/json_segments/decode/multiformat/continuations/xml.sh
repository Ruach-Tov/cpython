set -eu
. ./env.sh
for seed in 31 79; do
    "$W" compare_xml.py "$seed" >"times-$seed.csv"
    "$W" compare_xml.py <"times-$seed.csv" >"summary-$seed.csv"
done
