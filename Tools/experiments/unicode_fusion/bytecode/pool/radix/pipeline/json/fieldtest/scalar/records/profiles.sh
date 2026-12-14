set -eu
export PYTHONPATH=$PWD/deps PYTHONHASHSEED=1
for p in stock previous auto;do
    path=$p/python
    if test "$p" = stock;then path=$STOCK;fi
    PYTHONPYCACHEPREFIX=$PWD/cache/$p taskset -c 7 "$path" star.py "$p"
done
