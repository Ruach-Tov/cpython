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
    from test.support.import_helper import import_fresh_module
    stock=import_fresh_module("json")
    select("lazy")
    assert json.encoder._armed
    x = []
    x.append(x)
    def inner(o):
        return json.dumps({'inner':[1,2]})
    for value in [{}, [], (), Mapping(), Seq(), {'a': [True,None,2.5,'ą']},
                  {'b':1,'a':2}, x, [Obj()], {():1}, float('nan'), [float('inf')]]:
        for kw in ({}, {'sort_keys':True}, {'ensure_ascii':False}, {'indent':2},
                   {'skipkeys':True}, {'allow_nan':False}, {'separators':('~','!')},
                   {'default':inner}, {'separators':(None,1)}):
            expected=outcome(lambda:stock.dumps(value,**kw))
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

def lazy_checks():
    import weakref
    e=json._default_encoder
    cls=type(e)
    log=[]
    class Traced:
        def __init__(self, name, result):
            self.name=name
            self.result=result
        def __get__(self, instance, owner):
            log.append(self.name)
            return self.result
    orig=cls.default
    sep=cls.key_separator
    try:
        cls.default=Traced('default',lambda x:17)
        cls.key_separator=Traced('sep',sep)
        assert json.dumps({})=='{}'
        assert log==['default','sep']
        log.clear()
        assert json.dumps([Obj()])=='[17]'
        assert log==['default','sep']
        class Mutate:
            def __get__(self, instance, owner):
                owner.default=lambda self, obj: 32
                return sep
        cls.default=lambda self, obj: 31
        cls.key_separator=Mutate()
        assert json.dumps([Obj()])=='[31]'
        assert json.dumps([Obj()])=='[32]'
        class Throw:
            def __get__(self, *args):
                raise RuntimeError('observable')
        cls.default=Throw()
        assert outcome(lambda:json.dumps({}))[:2]==(RuntimeError,'observable')
    finally:
        cls.default=orig
        cls.key_separator=sep
    try:
        e.default=lambda obj: 71
        assert json.dumps([Obj()])=='[71]'
        e.check_circular=False
        assert json.dumps([Obj()])=='[71]'
        e.check_circular=True
        x=[Obj()]
        def again(obj):
            e.default=lambda o: 11
            return json.dumps(x)
        e.default=again
        assert json.dumps(x)=='["[11]"]'
        e.default=lambda obj: obj
        assert outcome(lambda:json.dumps(x))[0] is ValueError
        e.default=lambda obj: 55
        assert json.dumps(x)=='[55]'
        ref=weakref.ref(x[0])
        del x
        gc.collect()
        assert ref() is None
        assert outcome(lambda: json.encoder._lazy_run(None,1,e,None,None))[0] is TypeError
    finally:
        del e.default
        e.check_circular=True
    assert ''.join(e.iterencode({'x':1}))=='{"x": 1}'
    raw=json.encoder.c_make_encoder
    try:
        json.encoder.c_make_encoder=None
        assert json.dumps({'a':1})=='{"a": 1}'
    finally:
        json.encoder.c_make_encoder=raw


def guards():
    from test.support.import_helper import import_fresh_module
    mod=import_fresh_module('json')
    e=mod.encoder
    owner=mod._default_encoder
    select('lazy',e,owner)
    assert e._armed
    def probe():
        return e._lazy_run(owner,{},e.encode_basestring_ascii)
    assert probe()==('{}',)
    assert e._lazy_run(owner,{},lambda obj: None) is None
    for attr,alt in [('check_circular',False),('ensure_ascii',False),('allow_nan',False),
                     ('skipkeys',True),('sort_keys',True),('indent',0)]:
        old=getattr(owner,attr)
        setattr(owner,attr,alt)
        assert probe() is None
        setattr(owner,attr,old)
        assert probe()==('{}',)
    owner.default=lambda obj: 44
    assert probe() is None and mod.dumps([Obj()])=='[44]'
    del owner.default
    assert probe()==('{}',)
    for _ in range(50):
        assert outcome(lambda:mod.dumps([Obj()]))[0] is TypeError
        cyc=[]
        cyc.append(cyc)
        assert outcome(lambda:mod.dumps(cyc))[0] is ValueError
        cyc.clear()
        assert mod.dumps(cyc)=='[]'
    log=[]
    class Descriptor:
        def __get__(self,instance,cls):
            log.append('observed')
            return lambda obj: 93
    mod.JSONEncoder.default=Descriptor()
    assert probe() is None
    assert mod.dumps({})=='{}' and mod.dumps([Obj()])=='[93]'
    assert log==['observed','observed']
    mod=import_fresh_module('json')
    owner=mod._default_encoder
    e=mod.encoder
    select('lazy',e,owner)
    assert probe()==('{}',)
    owner.__dict__=dict(vars(owner),sort_keys=True)
    assert probe() is None
    assert mod.dumps({'b':1,'a':2})=='{"a": 2, "b": 1}'


guards()
exercise()
lazy_checks()
select('lazy',test_json.cjson.encoder,test_json.cjson._default_encoder)
assert test_json.cjson.encoder._armed
assert test_json.cjson.encoder._prepared_type is prepared.make_encoder
suite=unittest.defaultTestLoader.loadTestsFromModule(test_json)
sys.exit(not unittest.TextTestRunner().run(suite).wasSuccessful())
