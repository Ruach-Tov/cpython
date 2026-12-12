"""Invoke pyperformance's unmodified bm_json_dumps via pyperf."""
import sys,os,importlib.util,json,json.encoder as e
from official_dumps import main, CASES
import official_dumps as bench
name=os.path.basename(sys.argv[0]).split('_')[0]
def expected():
 return [json.dumps(getattr(bench,k)[0]) for k in CASES]
ref=expected()
if name!='stock':
 spec=importlib.util.spec_from_file_location('_json','./'+name+'.so')
 mod=importlib.util.module_from_spec(spec)
 spec.loader.exec_module(mod)
 e.c_make_encoder=mod.make_encoder
 e.encode_basestring=mod.encode_basestring
 e.encode_basestring_ascii=mod.encode_basestring_ascii
assert expected()==ref
main()
