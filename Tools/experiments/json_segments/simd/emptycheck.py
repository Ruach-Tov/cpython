import _json
from emptybench import *
class D(dict):
    def items(self):return [('from_items',{})]
class L(list):
    def __iter__(self):return iter([42])
class T(tuple):
    def __iter__(self):return iter([42])
class Custom(json.JSONEncoder):
    def encode(self,x):return 'custom'
def check(m,x,kw):
    switch(m)
    try:return json.dumps(x,**kw)
    except (ValueError,TypeError,OverflowError,RecursionError) as e:return type(e),str(e)
def main():
    mods=[load(k) for k in ['cdecimal','emptyfast']]
    count=0
    differences=[]
    for x in [v for k,v in cases()]+[D(),L(),T(),[D(),T(),L()],{(1,):[]},[object()]]:
        for kw in [{},{'sort_keys':True},{'skipkeys':True},{'indent':0},{'indent':'--'},
                   {'ensure_ascii':False},{'allow_nan':False},{'check_circular':False},
                   {'separators':('🐈','🐈')},{'separators':('',':')},{'cls':Custom},
                   {'default':lambda x:[]},{'separators':(1,2)}]:
            ref=check(mods[0],x,kw)
            stock=check(_json,x,kw)
            if ref!=stock:
                differences.append((type(x).__name__,list(kw),str(stock)[:50],str(ref)[:50]))
            for m in mods[1:]:
                got=check(m,x,kw)
                assert ref==got,(type(x),kw,ref,got)
                count+=1
    for m in mods:
        switch(m)
        assert json.dumps(D())=='{"from_items": {}}'
        assert json.dumps(L())==json.dumps(T())=='[42]'
        x=[];x.append(x)
        assert check(m,x,{})==check(_json,x,{})
        for f in (dict,list,tuple):
            enc=m.make_encoder({},None,m.encode_basestring_ascii,None,': ', ', ',False,False,True)
            assert ''.join(enc(f(),0))==json.dumps(f())
            try:enc(f(),object())
            except TypeError:pass
            else:raise AssertionError('invalid indent level ignored')
    assert len(differences)==18 and all('from_items' in row[3] for row in differences)
    print('18 pre-existing dict subclass differences vs 3.12.16')
    print(count,'comparisons plus cycle, subclass and direct API checks passed')
if __name__=='__main__':main()
