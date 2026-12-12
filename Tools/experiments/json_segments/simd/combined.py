from hier import *
h=Path('hierarchy.h').read_text()
# Use the existing flat plan for dense blocks. Allow more exceptional
# blocks when hexadecimal expansion forces scalar reclassification.
h=h.replace('if (active*4>blocks)', 'if (active*(hex ? 2 : 4)>blocks)')
h=h.replace('    for (size_t j=0;j<nr;j++) {','    if (!roots) for (size_t j=0;j<nr;j++) {').replace('        if (roots) {\n            // Resolve region in order via a scan cursor.\n            break;\n        }\n','')
h=h.replace('vsize(JSONWriter', 'small_size(JSONWriter')
s=Path('stream.h').read_text()
# Once the capacity is exceeded, keep the block map and reconstruct leaf bits during replay.
s=s.replace('size_t nr=0, used=0, capacity=0;', 'size_t nr=0, used=0, capacity=0, live=0;')
s=s.replace('if(used==capacity) { plan=NULL; continue; }','if(++live>blocks/4) { plan=NULL; continue; }')
s=s.replace('out[used++]=s|h;', 'if(used<capacity) out[used++]=s|h;')
s=s.replace('if(nr<regions) memmove','if(live>used) { *plan=4; w->pending=1+nr; return total; }\n        if(nr<regions) memmove')
code=h+s+'''
static VEC Py_ssize_t
vsize(JSONWriter *w, const uint8_t *p, Py_ssize_t n, int ascii)
{
    if (n >= 1000000)
        return stream_size(w,p,n,ascii);
    return small_size(w,p,n,ascii);
}
'''
t=Path('traverse.h').read_text().replace('uint64_t m=*leaf++;','uint64_t m=*saved==4 ? ~0ULL : *leaf++;')
Path('combined.h').write_text(code)
Path('combined_replay.h').write_text(t)
build('hy2',2,'combined.h','combined_replay.h')
