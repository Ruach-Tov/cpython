"""Run separately from benchmarks, using the temporary instrumented build."""
import ctypes
from pathlib import Path
import random, runpy, sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'ascii_probe'))
import _common
assert Path(_common.__file__).resolve().parent == root/'ascii_probe'
mode=ctypes.c_int.in_dll(ctypes.CDLL(_common.__file__),'probe_mode')
for i in range(1,5):
    mode.value=i
    runpy.run_path(str(root/'test_transform.py'))
    rng=random.Random(16)
    for j in range(100):
        fields=['['+'a'*rng.randrange(300)+']' for _ in range(j)]
        for c in ('\n','"','\\','🐈','\x00','<','\x7f','&'):
            x=fields+['['+c+']']+fields
            import json
            expected=json.dumps(''.join(s[1:-1] for s in x),ensure_ascii=False)
            assert _common.native(True,b'qse',x)==expected.encode()
            assert _common.native(False,b'qset',x,'猫')==expected+'猫'
print("All four diagnostic modes passed")
