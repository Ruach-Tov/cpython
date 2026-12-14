"""Census of application inputs, outside the timing process."""
import collections,csv,sys,json
from pathlib import Path
sys.path.insert(0,str(Path('deps').resolve()))
from cases import make
write=csv.writer(sys.stdout,lineterminator='\n').writerow
write(['case','route','type','calls'])
for row in csv.DictReader(open('audit.csv')):
    name=row['case']
    fn=make(name)
    fn()
    counts=collections.Counter()
    def profile(frame,event,arg):
        if event!='call':return
        if frame.f_code is json.dumps.__code__:
            counts['dumps',type(frame.f_locals['obj']).__name__]+=1
        elif frame.f_code is json.JSONEncoder.iterencode.__code__:
            counts['iterencode',type(frame.f_locals['o']).__name__]+=1
    sys.setprofile(profile)
    fn()
    sys.setprofile(None)
    for (route,typ),n in counts.items():write([name,route,typ,n])
