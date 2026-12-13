"""Generate an independent compact-record build from the retained C probe."""
from pathlib import Path
import shutil, subprocess, sys
dest=Path('batch_compact')
dest.mkdir(exist_ok=True)
for name in 'common.sh runs.h builder.h transform.h common.c producers.c'.split():
    shutil.copy(Path('batch_keep')/name,dest/name)
s=Path('batch.h').read_text()
s=s[:s.index('typedef struct {\n    Py_ssize_t used')] + s[s.index('#define BATCH_FIELDS'):]
s=s[:s.index('static int\nappend_masks')] + Path('compact.h').read_text() + s[s.index('static VEC inline Py_ssize_t'):]
def change(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
change('UINT64_MAX/8','(UINT64_C(1)<<22)')
change('MaskTape *tape','CompactTape *tape')
change('append_masks(&tape','pack_hits(&tape')
change('const Dirty64 *hits, Py_ssize_t count)','const uint32_t *words, Py_ssize_t count)')
change('while (count && (hits->key>>3) == (uint64_t)i) {','''while (count && (*words>>10) == (uint64_t)i) {
            uint32_t word = *words++;
            Dirty64 record = {.key=word>>7};
            if (word & 64) {
                memcpy(&record.mask,words,8);
                words += 2;
                count -= 2;
            }
            else record.mask = UINT64_C(1) << (word&63);''')
change('((hits->key>>1)&3)','((record.key>>1)&3)')
change('len,*hits++','len,record')
change('MaskTape *p = ins','CompactTape *p = ins')
change('p ? p->hits','p ? p->words')
(dest/'batch.h').write_text(s)
subprocess.run(['bash','common.sh',str(Path(sys.argv[1]).resolve())],cwd=dest,check=True)
