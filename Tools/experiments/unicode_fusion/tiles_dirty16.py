"""Sample every 17th sizing tile with rotating offsets. Linux x86-64."""
from pathlib import Path
import sys,shutil,subprocess
for mode in ('keep','compact'):
    src=Path('batch_'+mode)
    dest=Path('tile_'+mode)
    dest.mkdir(exist_ok=True)
    for name in ['runs.h','builder.h','producers.c','common.sh','common.c','transform.h']:
        shutil.copy(src/name,dest/name)
    s=(src/'batch.h').read_text()
    def insert(marker,text):
        global s
        assert s.count(marker)==1,marker
        s=s.replace(marker,text+'\n'+marker)
    insert('static int\nscan_fields(','''static unsigned tile_counter;
uint64_t stamps[8192][5];
unsigned samples_taken;
static inline uint64_t stamp_tile(void)
{
    _mm_lfence();
    uint64_t value = __rdtsc();
    _mm_lfence();
    return value;
}''')
    insert('        Py_ssize_t end = first+Py_MIN(n-first,BATCH_FIELDS);','''        int sample = (++tile_counter % 17 == 0 && samples_taken < 8192);
        uint64_t *row = stamps[samples_taken];
        if (sample) {
            row[0] = stamp_tile();
            row[1] = stamp_tile();
        }''')
    insert('        uint64_t extra;', '        if (sample) row[2] = stamp_tile();')
    insert('        bytes += extra;', '        if (sample) row[3] = stamp_tile();')
    insert('        first = end;', '''        if (sample) {
            row[4] = stamp_tile();
            samples_taken++;
        }''')
    (dest/'batch.h').write_text(s)
    subprocess.run(['bash','common.sh',str(Path(sys.argv[1]).resolve())],cwd=dest,check=True)
