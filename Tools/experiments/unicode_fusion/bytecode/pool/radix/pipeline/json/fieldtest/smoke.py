import sys
import _json
import json
assert _json.__spec__.origin == "built-in"
assert json.encoder._lazy_run(json._default_encoder,{},json.encoder.encode_basestring_ascii) == ('{}',)
assert json.loads('[1,2]',array_hook=tuple)==(1,2)
assert json.dumps({'b':1,'a':2},sort_keys=True)=='{"a": 2, "b": 1}'
assert json.dumps([object()],default=lambda x: json.dumps({}))=='["{}"]'
s=[]
s.append(s)
try:
    json.dumps(s)
except ValueError:
    pass
else:
    raise AssertionError
s.clear()
assert json.dumps(s)=='[]'
import _interpreters as sub
for i in range(3):
    ident=sub.create()
    try:
        assert sub.run_string(ident,"import json,_json; assert _json.__spec__.origin=='built-in'; assert json.dumps([1,2])=='[1, 2]'") is None
    finally:
        sub.destroy(ident)
print('isolated interpreter and three subinterpreters passed')
