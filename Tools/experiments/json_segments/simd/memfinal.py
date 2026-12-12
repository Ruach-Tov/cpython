from firstbench import *
import _json
p={'stock':_json,**{k:load('./'+k+'.so') for k in ['hy2','probe','memo']}}
for n in [128,4096,65536,1048576]:
 for mode in ['sparse','half','clean','hex']:
  for a in [True,False]:run('tail',n,make(n,'tail',mode),a,p,19,1600000,mode)
