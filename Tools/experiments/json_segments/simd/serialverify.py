"""Reuse the stream writer tests and probe failure before the first drain."""
from pathlib import Path
import sys, tempfile
from check import load
for name,limit in [('serial',4194304),('first',5242880)]:
    test=Path('streamcheck.py').read_text().replace('from streamio',f'from {name}io')
    exec(compile(test.replace('1048577',str(limit+1)),name+'check.py','exec'),{})
    writer=load(name+'vec').try_stream
    with tempfile.TemporaryFile() as f:
        for prefix in ('','🐈','\n','漢'):
            for pos in [*range(33),*range(880,1050),2048,4097,65536]:
                bad=prefix+'a'*pos+'\ud800'+'b'*48
                for x in ({'a':bad},{bad:'foo'},{'a':'漢'*5000,'b':bad},
                          {**{str(j):'x'*2048 for j in range(34)},'last':bad}):
                    assert writer(f.fileno(),x,1024) is False
                    assert f.tell()==0
    print(name,'3296 surrogate placements passed')
