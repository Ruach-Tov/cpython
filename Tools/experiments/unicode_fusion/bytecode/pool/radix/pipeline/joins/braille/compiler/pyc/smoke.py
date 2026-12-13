from pathlib import Path
import importlib.util
import sys
from weave_cache import enable,stats
from link import Site

def setup():
    enable(Path(importlib.util.find_spec('plotille').origin).parent)

if __name__=='__main__':
    setup()
    import plotille
    for _ in range(3):
        plotille.plot(range(68),range(68),width=64,height=20)
    sites = [s for s in vars(plotille._canvas).values() if type(s) is Site]
    print(stats,'analysis loaded:', 'analyze' in sys.modules)
    print(vars(sites[0])['bound'][:3] if sites and sites[0].bound else sites)
    assert sites[0].hits==2
