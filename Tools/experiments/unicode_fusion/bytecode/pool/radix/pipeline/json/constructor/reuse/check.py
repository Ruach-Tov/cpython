import gc
import json
import sys
import unittest
import weakref
from concurrent.futures import ThreadPoolExecutor
from test import test_json
from reuse import select, prepared

def outcome(fn):
    try:
        return fn()
    except Exception as exc:
        return type(exc), str(exc), getattr(exc, '__notes__', ())

class Mapping(dict):
    def items(self):
        return [('extra', 'value')]

class Seq(list):
    def __iter__(self):
        return iter([1, 2])

class Obj:
    pass

def exercise():
    x = []
    x.append(x)
    def inner(o):
        return json.dumps({'inner':[1,2]})
    for value in [{}, [], (), Mapping(), Seq(), {'a': [True,None,2.5,'ą']},
                  {'b':1,'a':2}, x, [Obj()], {():1}, float('nan'), [float('inf')]]:
        for kw in ({}, {'sort_keys':True}, {'ensure_ascii':False}, {'indent':2},
                   {'skipkeys':True}, {'allow_nan':False}, {'separators':('~','!')},
                   {'default':inner}, {'separators':(None,1)}):
            select('stock')
            expected=outcome(lambda:json.dumps(value,**kw))
            select('reuse')
            assert outcome(lambda:json.dumps(value,**kw)) == expected, (value,kw,expected)
    e=json.JSONEncoder()
    d={'b':2,'a':1}
    assert e.encode(d)=='{"b": 2, "a": 1}'
    e.sort_keys=True
    e.item_separator=' | '
    assert e.encode(d)=='{"a": 1 | "b": 2}'
    e.sort_keys=False
    e.item_separator=json.JSONEncoder.item_separator
    assert e.encode(d)=='{"b": 2, "a": 1}'
    assert ''.join(e.iterencode(d))==e.encode(d)
    assert e.iterencode({},True)==('{}',)
    calls=[]
    class Flag:
        def __bool__(self):
            calls.append(1)
            return True
    e.sort_keys=Flag()
    assert e.encode(d)=='{"a": 1, "b": 2}' and len(calls)==1
    e.sort_keys=False
    value=Obj()
    ref=weakref.ref(value)
    outer=[value]
    def recursive(o):
        e.default=lambda _: 7
        return e.encode(outer)
    e.default=recursive
    assert e.encode(outer)=='["[7]"]'
    def fail(o):
        raise RuntimeError('stop')
    e.default=fail
    assert outcome(lambda:e.encode(outer))[0] is RuntimeError
    e.default=lambda _: 42
    assert e.encode(outer)=='[42]'
    assert outcome(lambda:e.encode(x))[0] is ValueError
    x.clear()
    assert e.encode(x)=='[]'
    del value, outer
    gc.collect()
    assert ref() is None
    old=json.encoder.c_make_encoder
    try:
        log=[]
        def factory(*args):
            log.append(1)
            return old(*args)
        json.encoder.c_make_encoder=factory
        assert json.dumps({})=='{}' and log==[1]
    finally:
        json.encoder.c_make_encoder=old
    assert outcome(lambda:json.encoder._prepared_run(1))[0] is TypeError
    def thread(i):
        for _ in range(100):
            assert json.dumps({'i':i})=='{"i": %d}' % i
            assert json.dumps([Obj()],default=lambda _:i)=='[%d]'%i
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(thread,range(32)))

exercise()
select('reuse',test_json.cjson.encoder)
assert test_json.cjson.encoder._prepared_type is prepared.make_encoder
suite=unittest.defaultTestLoader.loadTestsFromModule(test_json)
sys.exit(not unittest.TextTestRunner().run(suite).wasSuccessful())
