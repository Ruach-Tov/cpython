set -eu
. ./env.sh
cc -O2 -fPIC -shared ../profile/sample.c -o sample.so
sed '/^import measure/d; /^import weave/d; /^for shape,text/,$d' ../profile/sample.py >sample.py
cat >>sample.py <<'PY'
import bench_decision as b
for kind,order,pct,text in b.cases():
    if (kind,order,pct) != ('xml','first',10): continue
    shape = 'xml_first10'
    for flag in (False, True):
        label = 'early' if flag else 'eager'
        fn = b.compile_plan(b.fields,*b.formulas,where=b.conditions,withdraw=flag).xml()
        assert fn.native(text)==b.reference(kind,text)
PY
sed -n '/^        assert sampler.begin/,$p' ../profile/sample.py | sed 's/process_time()+4/process_time()+8/' >>sample.py
taskset -c 2 "$W" -P sample.py >"$1.csv"
