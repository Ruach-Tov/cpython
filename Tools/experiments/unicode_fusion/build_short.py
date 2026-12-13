"""Build isolated sizing, replay and combined probes against 2d20187."""
from pathlib import Path
import shutil, subprocess, sys

def edit(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new)

for mode in ('size','copy','both'):
    dest=Path('short_'+mode)
    dest.mkdir(exist_ok=True)
    for f in 'common.sh runs.h producers.c builder.h common.c'.split():
        shutil.copy(f,dest/f)
    s=Path('transform.h').read_text()
    if mode!='copy':
        s=edit(s,'static int\nfiltered_slices(', 'static VEC int\nfiltered_slices(')
        marker="            Py_ssize_t before = t->size.size;\n            if (!filtered_string(t,path,s,1)) return 0;"
        s=edit(s,marker,'''            /* One JSON vector per short, exact ASCII field. Dirty
               fields retain the generic expansion and error paths. */
            if (!t->out.data && path == 2 && PyUnicode_CheckExact(s) &&
                PyUnicode_IS_ASCII(s)) {
                Py_ssize_t len = PyUnicode_GET_LENGTH(s)-2;
                if (len > 0 && len <= 64) {
                    const Py_UCS1 *p = PyUnicode_1BYTE_DATA(s)+1;
                    __m512i v = len == 64 ? _mm512_loadu_si512(p) :
                        _mm512_mask_loadu_epi8(_mm512_set1_epi8(65),
                                               (UINT64_C(1)<<len)-1,p);
                    __mmask64 low = _mm512_cmplt_epu8_mask(v,_mm512_set1_epi8(32));
                    __mmask64 punct = _kor_mask64(
                        _mm512_cmpeq_epi8_mask(v,_mm512_set1_epi8(34)),
                        _mm512_cmpeq_epi8_mask(v,_mm512_set1_epi8(92)));
                    if (_kortestz_mask64_u8(low,punct)) {
                        if (reserve(&t->size,len) < 0) return 0;
                        last_clean = s;
                        continue;
                    }
                }
            }
'''+marker)
    if mode!='size':
        marker='        if (t->out.data && (ins->state.clean_groups & mask)) {'
        s=edit(s,marker,marker+'''
            if (t->out.kind == 1) {
                char *dst = (char *)t->out.data;
                Py_ssize_t at = t->out.at;
                for (; i<end; i++) {
                    PyObject *s = PyTuple_GET_ITEM(src,i);
                    Py_ssize_t len = PyUnicode_GET_LENGTH(s)-2;
                    if (len <= 0) continue;
                    if (len > t->size.size-at) return 0;
                    memcpy(dst+at,PyUnicode_1BYTE_DATA(s)+1,len);
                    at += len;
                }
                t->out.at = at;
                continue;
            }''')
    (dest/'transform.h').write_text(s)
    subprocess.run(['bash','common.sh',str(Path(sys.argv[1]).resolve())],cwd=dest,check=True)
