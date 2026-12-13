"""Untimed response distribution, source inspection and optional lifetime window."""
import ast
import gc
import hashlib
import os
from pathlib import Path
import statistics
import sys
import adventure
from adventure.game import Game
from cave_speedrun import ROUTES,blocks,route,run,validate

def profile(name):
    steps=route(name)
    sizes=[]; fragments=[]; words=[]; rooms=set()
    do_command=Game.do_command
    write=Game.write
    def command(self,phrase):
        fragments.append(0)
        result=do_command(self,phrase)
        sizes.append(len(result.encode()))
        words.append(tuple(phrase))
        rooms.add(getattr(getattr(self,'loc',None),'n',0))
        return result
    def emit(self,text):
        if fragments and text:
            fragments[-1]+=1
        return write(self,text)
    try:
        Game.do_command=command
        Game.write=emit
        responses=validate(name,steps)
    finally:
        Game.do_command=do_command
        Game.write=write
    groups=blocks(steps)
    # save(savefile) is a command even though its CPU cost is reported separately.
    prompts=sum(len(g) for k,g in groups if k=='play')
    print(name,'game commands',len(words),'timed play inputs',prompts,
          'distinct commands',len(set(words)),'rooms',len(rooms-{0}),
          'response bytes',sum(sizes),'median',statistics.median(sizes),
          'p95',statistics.quantiles(sizes,n=20,method='inclusive')[18],'max',max(sizes),
          'writes',sum(fragments),'multi-write',sum(n>1 for n in fragments),
          'max writes',max(fragments))
    print('expected reply bytes',len(''.join(responses).encode()))
    for mode in ('cached','status'):
        gc.collect()
        if hasattr(sys,'_str_life'):
            os.environ['STR_REPORT']=str(Path(f'cave_{name}_{mode}.trace').resolve())
        _,data=run(name,steps,groups,mode,probe=hasattr(sys,'_str_life'))
        print(mode,len(data),hashlib.sha256(data).hexdigest())

if __name__=='__main__':
    for path in sorted(Path(adventure.__file__).parent.glob('*.py')):
        tree=ast.parse(path.read_bytes())
        print(path.name,'f-strings',sum(isinstance(n,ast.JoinedStr) for n in ast.walk(tree)))
    for name in ROUTES:
        profile(name)
