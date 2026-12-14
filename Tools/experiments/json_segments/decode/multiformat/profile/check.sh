set -eu
tree=$(dirname "$W")
mkdir -p sanitized
cc -O1 -g -fPIC -shared -Wall -Werror -fsanitize=address,undefined \
   -I.. -I"$tree" -I"$tree/Include" fast/formats.c -o sanitized/_weave_formats.so
cd ..
export PYTHONPATH="$PWD/profile/fast:$PWD/shared:$PWD"
"$W" -X dev verify.py profile/fast
"$W" -X dev - <<'PY'
import weave
t = weave.native.xml_target('row','a','b',weave.compile_sum(),True)
for args in [(), ('x',), (1,{}), ('x',[]), ('x',{},None)]:
    try:
        t.start(*args)
    except TypeError:
        continue
    raise AssertionError(args)
t.start('root', {})
t.end('root')
assert t.close() == 0
PY
ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1 \
   LD_PRELOAD=$(cc -print-file-name=libasan.so) PYTHONPATH="$PWD/profile/sanitized:$PWD/shared:$PWD" \
   "$W" -X dev verify.py profile/sanitized
"$W" -m unittest test.test_xml_etree test.test_xml_etree_c
