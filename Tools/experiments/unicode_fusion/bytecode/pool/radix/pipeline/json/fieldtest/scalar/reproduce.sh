set -eu
: "${TREE:?}" "${STOCK:?}" "${LAZY:?}" "${FIELD:?}"
export TREE STOCK LAZY FIELD
ln -s "$FIELD/auto" previous
ln -s "$FIELD/deps" deps
ln -s "$LAZY/sample.so" sample.so
bash build.sh
bash test.sh
bash sanitize.sh
bash counter.sh
sha256sum auto/python scalar.h inject.py cases.py >local.freeze
bash measure.sh
sha256sum -c local.freeze
PYTHONHASHSEED=1 PYTHONPATH=$PWD/deps auto/counted counter.py focus1.csv sealed1.csv >counts.csv
bash profiles.sh >star.txt
python3 report.py
