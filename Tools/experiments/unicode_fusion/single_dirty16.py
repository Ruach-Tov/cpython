"""Isolated single-field emission probe. Keep the existing bounds and hex path."""
from pathlib import Path
import sys,shutil,subprocess
src=Path('batch_keep')
dest=Path('dirty_single')
dest.mkdir(exist_ok=True)
for name in ['runs.h','builder.h','producers.c','common.sh','common.c','transform.h']:
    shutil.copy(src/name,dest/name)
s=(src/'batch.h').read_text()
guard='if (!(hit.key & 1) && (bits & (bits-1)))'
assert s.count(guard)==1
(dest/'batch.h').write_text(s.replace(guard,'if (!(hit.key & 1) && (n == 16 || (bits & (bits-1))))'))
subprocess.run(['bash','common.sh',str(Path(sys.argv[1]).resolve())],cwd=dest,check=True)
