"""Check Python-visible encoder behavior against a separate stock build."""
import _json, json, inspect, sys, gc, weakref, hashlib
from concurrent.futures import ThreadPoolExecutor

def probe(fn,*args,**kw):
    try: return repr(fn(*args,**kw))
    except Exception as exc:return type(exc).__name__,str(exc)
for fn in (_json.encode_basestring_ascii,_json.encode_basestring,_json.scanstring):
    print(fn.__name__,fn.__text_signature__,fn.__doc__)
    for args in ((),(42,),('x\n☺',),('a','b')):
        print(probe(fn,*args))
class N(int):
    def __repr__(self):raise AssertionError
for flag in (True,False):
    enc=_json.make_encoder({},None,_json.encode_basestring_ascii,None,': ', ', ',False,False,flag)
    for obj in (None,True,False,N(42),-0.,float('inf'),float('nan'),10**1024):
        print(probe(enc,obj,0),probe(enc,obj=obj,_current_indent_level=0))
    print(probe(enc,None,object()))
class Item:pass
item=Item()
ref=weakref.ref(item)
for _ in range(10):
    assert json.dumps([item],default=lambda _:json.dumps(False))=='["false"]'
    assert probe(json.dumps,item)[0]=='TypeError'
del item
gc.collect()
assert ref() is None
def work(i):
    for _ in range(100):
        assert json.dumps(i)==str(i)
        assert json.dumps(float(i))==repr(float(i))
        assert json.dumps([Item()],default=lambda _:i)=='[%d]'%i
with ThreadPoolExecutor(4) as pool:list(pool.map(work,range(16)))
# A descriptor must be read even if the numeric root needs no callback.
cls=json.JSONEncoder
old=cls.default
events=[]
class D:
    def __get__(self,obj,tp):
        events.append('called')
        return lambda obj:13
try:
    cls.default=D()
    assert json.dumps(0)=='0' and json.dumps(Item())=='13'
    assert events==['called','called']
finally:
    cls.default=old
