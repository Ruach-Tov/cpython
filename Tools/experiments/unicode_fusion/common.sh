set -eu
v5=${1:?pass the v5 scratch build directory}
inc=$(python3 -c 'import sysconfig;print(sysconfig.get_path("include"))')
if [ "${SANITIZE:-0}" = 1 ]; then
    set -- -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all
else
    set -- -O3
fi
gcc "$@" -shared -fPIC -I"$inc" -I"$inc/internal" -I"$v5" \
    -DDEFER_FLOAT=1 -DARRAY_RUNS=1 -DVECTOR_MIN=16 \
    "$v5/splitcore.o" common.c producers.c "$v5/emit8.o" "$v5/regpack.o" \
    -o "_common$(python3-config --extension-suffix)"
