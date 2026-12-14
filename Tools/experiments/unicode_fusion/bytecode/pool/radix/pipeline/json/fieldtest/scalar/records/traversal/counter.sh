set -eu
v="$LAZY/v5"
cd auto
sed -e '1i unsigned long planned_rows, planned_fields;' \
    -e '/r->sequence = NULL;/a\    planned_rows += n; planned_fields += n*r->width;' Modules/combined_json.c >Modules/counted.c
gcc -O2 -fPIC -I. -IInclude -IInclude/internal -IModules -I"$v" -I"$LAZY" -DDEFER_FLOAT=1 -DARRAY_RUNS=1 -DVECTOR_MIN=16 -c Modules/counted.c -o Modules/counted.o
gcc -Xlinker -export-dynamic -o counted Programs/python.o Modules/current_scan.o Modules/counted.o "$v/splitsinks-316.o" "$v/regpack.o" "$v/emit8.o" -Wl,--whole-archive libpython3.16.a -Wl,--no-whole-archive -ldl -lm
