set -eu
"$STOCK" -I -S validate.py >projection.stock
for p in previous/python auto/python auto/ubsan; do
    "$p" -I -S -X dev validate.py >projection.actual
    cmp projection.stock projection.actual
done
