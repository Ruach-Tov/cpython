"""Derive the first-buffer validation variant from the synchronous writer."""
from pathlib import Path

# Reuse the same serializer for validated blocks. Check non-ASCII SIMD
# lanes and scalar tails while filling the first scratch buffer.
leaf=Path('utf8leaf.h').read_text()
walk=leaf[leaf.index('static VEC inline Py_ssize_t\nu8walk'):]
walk=walk.replace('u8walk(', 'checked_walk(')
walk=walk.replace('else if (out && !esc) {','''else if (out && !esc) {
            if (_mm512_cmplt_epu32_mask(_mm512_sub_epi32(v,_mm512_set1_epi32(0xd800)),
                                        _mm512_set1_epi32(2048))) return -1;''')
assert walk.count('if (out) pos=u8one')==2
walk=walk.replace('if (out) pos=u8one(out,pos,c);',
                  'if (Py_UNICODE_IS_SURROGATE(c)) return -1; else if (out) pos=u8one(out,pos,c);')

s=Path('streamvec.h').read_text()
def edit(old,new):
    global s
    assert s.count(old)==1,old
    s=s.replace(old,new)

edit('    int fd, count;', '''    int fd, count, index, total, validated, invalid;
    Py_ssize_t consumed;
    PyObject *owners[2*MAX_FIELDS];''')
edit('static int drain(Stream *w)\n{','''static int valid_suffix(PyObject *,Py_ssize_t);

static int drain(Stream *w)
{
    // No output is visible until every unconsumed leaf has been checked.
    if (!w->validated) {
        for (int i=w->index;i<w->total;i++) {
            if (!valid_suffix(w->owners[i],i==w->index ? w->consumed : 0)) {
                w->invalid=1;
                return 0;
            }
        }
        w->validated=1;
    }''')
edit('static VEC int valid_leaf(PyObject *s)','static VEC int valid_suffix(PyObject *s,Py_ssize_t skip)')
edit('Py_ssize_t i=0,n=PyUnicode_GET_LENGTH(s);','Py_ssize_t i=skip,n=PyUnicode_GET_LENGTH(s);')
edit('w->used+=u8walk(p,kind,take,w->buf+w->used);','''Py_ssize_t out=w->validated ? u8walk(p,kind,take,w->buf+w->used)
                                        : checked_walk(p,kind,take,w->buf+w->used);
            if (out<0) {
                w->invalid=1;
                return 0;
            }
            w->used+=out;
            w->consumed+=take;''')
edit('''    w->buf[w->used++]='"';
    return 1;''','''    w->buf[w->used++]='"';
    w->index++;
    w->consumed=0;
    return 1;''')
edit('PyObject *x,*keys[MAX_FIELDS],*vals[MAX_FIELDS];','PyObject *x;')
edit('Stream w;', '''Stream w;
    w.index=w.consumed=w.validated=w.invalid=0;''')
edit('if (!valid_leaf(key) || !valid_leaf(val)) Py_RETURN_FALSE;',
     'if (!PyUnicode_CheckExact(key) || !PyUnicode_CheckExact(val)) Py_RETURN_FALSE;')
edit('keys[count]=key;\n        vals[count++]=val;', '''w.owners[2*count]=key;
        w.owners[2*count+1]=val;
        count++;''')
edit('    int ok=0;', '    w.total=2*count;\n    int ok=0;')
s=s.replace('keys[i]','w.owners[2*i]').replace('vals[i]','w.owners[2*i+1]')
edit('    if (!ok) return NULL;', '    if (w.invalid) Py_RETURN_FALSE;\n    if (!ok) return NULL;')
s=s.replace('1048576','5242880')
Path('firstvec.h').write_text(walk+'\n'+s)
exec(Path('streambuild.py').read_text().replace('streamvec','firstvec'))
