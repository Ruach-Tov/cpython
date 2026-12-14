set -eu
v="$LAZY/v5"
cd auto
flags="-fsanitize=undefined -fno-sanitize-recover=all"
gcc $flags -O1 -g -fPIC -I. -IInclude -IInclude/internal -IModules -I"$v" -I"$LAZY" -DDEFER_FLOAT=1 -DARRAY_RUNS=1 -DVECTOR_MIN=16 -c Modules/combined_json.c -o Modules/ubsan.o
gcc $flags -Xlinker -export-dynamic -o ubsan Programs/python.o Modules/current_scan.o Modules/ubsan.o "$v/splitsinks-316.o" "$v/regpack.o" "$v/emit8.o" -Wl,--whole-archive libpython3.16.a -Wl,--no-whole-archive -ldl -lm
cd ..
auto/ubsan -I -X dev verify.py >verify.san
cmp verify.stock verify.san
auto/ubsan -I -X dev api.py >api.san
cmp api.stock api.san

auto/ubsan -I -X dev check.py >check.san
cmp check.stock check.san

auto/ubsan -I -X dev layout.py >layout.san
cmp layout.stock layout.san
