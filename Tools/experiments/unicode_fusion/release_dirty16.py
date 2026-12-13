"""Isolate assertion sensitivity while retaining the same v5 objects."""
from pathlib import Path
import sys,shutil,subprocess
for mode in ('keep','compact','stage'):
    dest=Path('release_'+mode)
    dest.mkdir(exist_ok=True)
    src=Path('pre_class' if mode=='stage' else 'batch_'+mode)
    for name in ['runs.h','builder.h','producers.c']:
        shutil.copy(name,dest/name)
    for name in ['common.c','transform.h']+(['batch.h'] if mode!='stage' else []):
        shutil.copy(src/name,dest/name)
    (dest/'common.sh').write_text(Path('common.sh').read_text().replace('-O3','-O3 -DNDEBUG'))
    subprocess.run(['bash','common.sh',str(Path(sys.argv[1]).resolve())],cwd=dest,check=True)
