from nestedbench import p,run
import json,sysconfig,hashlib
from pathlib import Path
root=Path(sysconfig.get_path('purelib'))
files=['uv-0.13.13.dist-info/sboms/uv.cyclonedx.json',
       'pydantic_core-2.46.4.dist-info/sboms/pydantic-core.cyclonedx.json',
       'jsonschema/benchmarks/issue232/issue.json',
       'cryptography-50.0.0.dist-info/sboms/cryptography-rust.cyclonedx.json',
       'playwright/driver/package/lib/tools/cli-client/help.json',
       'scipy/stats/tests/data/studentized_range_mpmath_ref.json',
       'pillow-13.0.0.dist-info/sboms/pillow-13.0.0.cdx.json',
       'rpds_py-2026.6.3.dist-info/sboms/rpds-py.cyclonedx.json']
if __name__=='__main__':
 for name in files:
  path=root/name
  if not path.is_file():continue
  raw=path.read_bytes()
  data=json.loads(raw)
  for a in (True,False):
   run(name,len(raw),data,a,p,25,2000000,hashlib.sha256(raw).hexdigest())
