import unittest,sys,json
from test import test_json
from dictbench import mods,select
m=mods['ctor']
select(m)
e=test_json.cjson.encoder
e.c_make_encoder,e.encode_basestring,e.encode_basestring_ascii=m.make_encoder,m.encode_basestring,m.encode_basestring_ascii
for enc in (e,json.encoder):
    enc.c_encode_basestring_ascii=m.encode_basestring_ascii
    enc.c_encode_basestring=m.encode_basestring
assert test_json.cjson._default_encoder.iterencode.__globals__['c_make_encoder'] is m.make_encoder
assert test_json.cjson.dumps({'x':1})=='{"x": 1}'
suite=unittest.defaultTestLoader.loadTestsFromModule(test_json)
sys.exit(not unittest.TextTestRunner().run(suite).wasSuccessful())
