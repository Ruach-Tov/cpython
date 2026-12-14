set -eu
: "${TREE:?GIL Weave tree}" "${STOCK:?stock executable}" "${LAZY:?prepared lazy working directory}"
export TREE STOCK LAZY
mkdir -p wheels
python3 -m pip download --only-binary=:all: --no-deps -r pins.txt -d wheels
sha256sum -c wheels.sha256
python3 -m pip install --no-index --find-links=wheels --no-deps --no-compile -r pins.txt --target deps
bash build.sh
auto/python -I -S smoke.py
python3 run.py regression 591 16 >regfinal.csv
python3 run.py holdout 713 16 >holdfinal.csv
python3 run.py regression 944 16 >regrepeat.csv
python3 run.py holdout 173 16 >holdrepeat.csv
export PYTHONHASHSEED=1 TZ=UTC LC_ALL=C.UTF-8
PYTHONPYCACHEPREFIX=$PWD/cache/audit "$TREE/python" audit.py regfinal.csv holdfinal.csv >audit.csv
PYTHONPYCACHEPREFIX=$PWD/cache/auto auto/python inputs.py >inputs.csv
python3 collect.py
python3 run.py recheck 325 32 >recheck.csv
python3 summary.py recheck.csv >watch.csv
