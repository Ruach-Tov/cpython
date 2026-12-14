set -eu
test ! -e auto
cp -R "$TREE" auto
v="$LAZY/v5"
python3 "$FIELD/stage.py" auto "$v"
python3 inject.py auto/Modules/combined_json.c
python3 patch.py auto/Modules/combined_json.c
python3 install.py auto/Modules/combined_json.c "$MULTI"
cd auto
for name in Modules/current_scan Modules/combined_json Programs/python;do
    gcc -O2 -fPIC -I. -IInclude -IInclude/internal -IModules -I"$v" -I"$LAZY" -DDEFER_FLOAT=1 -DARRAY_RUNS=1 -DVECTOR_MIN=16 -c "$name.c" -o "$name.o"
done
gcc -Xlinker -export-dynamic -o python Programs/python.o Modules/current_scan.o Modules/combined_json.o "$v/splitsinks-316.o" "$v/regpack.o" "$v/emit8.o" -Wl,--whole-archive libpython3.16.a -Wl,--no-whole-archive -ldl -lm
./python -I -S -c 'import _json,json;print(_json,json.__file__);assert _json.__spec__.origin=="built-in"; assert json.encoder._lazy_run(json._default_encoder,{},json.encoder.encode_basestring_ascii)==("{}",)'
