"""Isolated one-pass sizing builds. Use the matching original replay and tape."""
from pathlib import Path
import shutil,sys,subprocess
for prefix in sys.argv[2:] or ['batch','clock']:
    for mode in ('keep','compact'):
        src=Path(prefix+'_'+mode)
        dest=Path('direct_'+str(src))
        dest.mkdir(exist_ok=True)
        for name in ['common.sh','runs.h','builder.h','producers.c','common.c','transform.h']:
            shutil.copy(src/name,dest/name)
        shutil.copy('fused_tile.h',dest)
        s=(src/'batch.h').read_text()
        s=s[s.index('typedef struct {',s.index('} Span64;')):]
        s=s[:s.index('/* Flatten each tile')]+ '#include "fused_tile.h"\n\n'+s[s.index('/* Allocation failure'):]
        s=s.replace('    Span64 spans[4*BATCH_FIELDS];\n','').replace('    uint64_t keys[4*BATCH_FIELDS];\n','')
        start=s.index('        unsigned blocks = 0;')
        stop=s.index('#ifdef BATCH_RESCAN',start)
        s=s[:start]+'''        int used = size_tile(src,first,end,hits,&length);
        if (used < 0) goto skip;
'''+s[stop:]
        assert 'Span64' not in s and 'keys[' not in s
        (dest/'batch.h').write_text(s)
        subprocess.run(['bash','common.sh',str(Path(sys.argv[1]).resolve())],cwd=dest,check=True)
