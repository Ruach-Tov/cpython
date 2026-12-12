"""Exercise the str, bytes and stream methods on the same split extension."""
from pathlib import Path
from check import load,switch
import _json,sys,types
import v5io
m=v5io.encoder
def run(path,text,**env):
    exec(compile(text,path,'exec'),dict(__name__='__main__',**env))
run('emitcheck.py',Path('emitcheck.py').read_text().replace("m=load('realize')","m=split"),split=m)
switch(_json)
run('utf8check.py',Path('utf8check.py').read_text().replace("m=load('bytesplan')","m=split"),split=m)
# Reuse the test oracle without loading the historical bytesplan extension.
oracle=types.ModuleType('utf8check')
oracle.m=m
exec(Path('utf8check.py').read_text().replace("m=load('bytesplan')",""),vars(oracle))
sys.modules['utf8check']=oracle
sys.modules['splitio']=v5io
src=Path('serialverify.py').read_text()
src=src.replace("[('serial',4194304),('first',5242880)]","[('split',5242880)]")
src=src.replace("writer=load(name+'vec').try_stream","writer=split.try_stream")
run('serialverify.py',src,split=m)
