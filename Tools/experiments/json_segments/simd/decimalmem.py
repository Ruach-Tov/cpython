import csv,sys,_json
from numbench import payload,load,switch,measure,json
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['case','encoder','result','peak'])
mods={'stock':_json,**{x:load('./'+x+'.so') for x in ('combinednum','staged','cdecimal','portable','irdecimal')}}
for k in ('random','floats','rows','mixed'):
    switch(_json)
    x=payload(k)
    expected=json.dumps(x,ensure_ascii=False)
    for name,m in mods.items():
        switch(m)
        assert json.dumps(x,ensure_ascii=False)==expected
        peak,_,result=sorted(measure(x,False,expected) for _ in range(5))[2]
        w.writerow([k,name,result,peak])
