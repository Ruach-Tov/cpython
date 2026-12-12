from numbench import payload,load,run,mods
from firstbench import rng
import sys,statistics as st,json,csv
variants={'stock':mods['stock'],'cpp':mods['both']}
variants.update({k:load('./'+k+'.so') for k in sys.argv[1:]})
rng.seed(813)
for name in ['random','floats','rows','mixed','events','repeat','binary','cents','whole','scientific']:
 if name=='binary':
  import struct
  x=[v for v, in struct.iter_unpack('<d',rng.randbytes(65536*8))]
 elif name=='cents':x=[i/100 for i in range(65536)]
 elif name=='whole':x=list(map(float,range(65536)))
 elif name=='scientific':x=[rng.random()*1e-100 for i in range(65536)]
 else:x=payload(name)
 run(name,len(x),x,False,variants,21,2200000)
