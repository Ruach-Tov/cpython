# Run in a scratch copy after building both C probes.
set -eu
v5=${1:?absolute v5 build path}
for mode in keep compact; do
    dest=san_direct_$mode
    mkdir -p "$dest"
    cp direct_batch_"$mode"/{fused_tile.h,common.c,common.sh,builder.h,batch.h,transform.h,runs.h,producers.c} "$dest/"
    (cd "$dest"
     SANITIZE=1 bash common.sh "$v5"
     ASAN_OPTIONS=detect_leaks=0 LD_PRELOAD=$(gcc -print-file-name=libasan.so) PYTHONMALLOC=malloc PYTHONPATH=.. python3 -c 'import _common;import test_tile,test_batch,test_classes,test_transform,test_native,test_common')
done
