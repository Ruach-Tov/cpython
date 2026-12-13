/* A filter handles a stream of Unicode scalars, never the UTF-8 code units.
   Path 1 is identity. Push JSON by appending bit 0 and HTML with bit 1.
   Substitution reads from the innermost bit to the outermost. */
#define FILTER_LIMIT 8
typedef struct {
    unsigned path;
    int n;
    char spelling[32];
} Replacement;

typedef struct {
    Replacement cache[128];
    PyObject *active[NP_DEPTH];
    Size size;
    Output out;
    int utf8;
} Transform;

static inline int
put_ascii(Transform *t, const char *p, Py_ssize_t n)
{
    if (!t->out.data) return reserve(&t->size,n) == 0;
    if (n > t->size.size - t->out.at) return 0;
    literal(&t->out,p,n);
    return 1;
}

static const char *
json_spelling(unsigned ch, char hex[7])
{
    switch (ch) {
        case '"': return "\\\"";
        case '\\': return "\\\\";
        case '\b': return "\\b";
        case '\f': return "\\f";
        case '\n': return "\\n";
        case '\r': return "\\r";
        case '\t': return "\\t";
        default:
            if (ch >= 32) return NULL;
            memcpy(hex,"\\u0000",7);
            hex[4] = "0123456789abcdef"[ch >> 4];
            hex[5] = "0123456789abcdef"[ch & 15];
            return hex;
    }
}

/* Cache short expansions. Longer spellings stream in pieces, keeping
   auxiliary storage independent of their total output length. */
static int
expand_char(Transform *t, unsigned path, unsigned ch)
{
    Replacement *slot = &t->cache[ch];
    if (slot->path == path) return put_ascii(t,slot->spelling,slot->n);
    char buf[2][32];
    buf[0][0] = (char)ch;
    int n = 1, side = 0;
    for (unsigned k=path; k>1; k >>= 1) {
        int used = 0;
        for (int i=0; i<n; i++) {
            unsigned c = (unsigned char)buf[side][i];
            char hex[7];
            const char *s = k & 1 ? entities[c] : json_spelling(c,hex);
            int len = s ? (int)strlen(s) : 1;
            if (len > 32-used) {
                /* Reprocess this layer in isolation, then the outer ones. */
                for (int j=0; j<n; j++) {
                    c = (unsigned char)buf[side][j];
                    s = k & 1 ? entities[c] : json_spelling(c,hex);
                    if (s) {
                        for (; *s; s++) {
                            if (!expand_char(t,k >> 1,(unsigned char)*s)) return 0;
                        }
                    }
                    else if (!expand_char(t,k >> 1,c)) return 0;
                }
                return 1;
            }
            if (s) memcpy(buf[1-side]+used,s,len);
            else buf[1-side][used] = (char)c;
            used += len;
        }
        side = 1-side;
        n = used;
    }
    memcpy(slot->spelling,buf[side],n);
    slot->path = path;
    slot->n = n;
    return put_ascii(t,slot->spelling,n);
}

static inline int
special_ascii(unsigned path, unsigned ch)
{
    if (ch == '"') return 1;
    /* A power of two is JSON only. All one bits means HTML only. */
    if (ch < 32 || ch == 92) return (path & (path+1)) != 0;
    return (path & (path-1)) && entities[ch] != NULL;
}

/* Expand one identical 64-lane block with a verified pair spelling. */
static VEC int
repeat_pair(Transform *t, const char *pair)
{
    if (!t->out.data) return reserve(&t->size,128) == 0;
    if (t->size.size-t->out.at < 128) return 0;
    if (t->out.kind == 1) {
        unsigned char *dst = (unsigned char *)t->out.data + t->out.at;
        __m512i x = _mm512_set1_epi16(pair[0] | ((unsigned)pair[1]<<8));
        _mm512_storeu_si512(dst,x);
        _mm512_storeu_si512(dst+64,x);
        t->out.at += 128;
    }
    else {
        for (int i=0; i<64; i++) literal(&t->out,pair,2);
    }
    return 1;
}

/* A power of two contains only JSON layers. All ones means only
   HTML layers. Mixed stacks require the union, in either order. */
static VEC inline __mmask64
filter_mask(__m512i v, unsigned path)
{
    __mmask64 m = _mm512_cmpeq_epi8_mask(v,_mm512_set1_epi8('"'));
    if (path & (path+1)) {
        m = _kor_mask64(m, _mm512_cmplt_epu8_mask(v,_mm512_set1_epi8(32)));
        m = _kor_mask64(m, _mm512_cmpeq_epi8_mask(v,_mm512_set1_epi8(92)));
    }
    if (path & (path-1)) {
        __mmask64 quotes = _kor_mask64(
            _mm512_cmpeq_epi8_mask(v,_mm512_set1_epi8('&')),
            _mm512_cmpeq_epi8_mask(v,_mm512_set1_epi8(39)));
        __mmask64 angles = _kor_mask64(
            _mm512_cmpeq_epi8_mask(v,_mm512_set1_epi8('<')),
            _mm512_cmpeq_epi8_mask(v,_mm512_set1_epi8('>')));
        m = _kor_mask64(m, _kor_mask64(quotes,angles));
    }
    return m;
}

/* Return the number of complete ordinary bytes preceding the first
   interesting block. The caller retains responsibility for the tail. */
#ifdef FUSION_LLVM_PREFIX
extern __attribute__((visibility("hidden"))) Py_ssize_t
json_prefix(const char *, Py_ssize_t);
#else
static VEC __attribute__((noinline)) Py_ssize_t
json_prefix(const char *src, Py_ssize_t n)
{
    Py_ssize_t i = 0;
    for (; n-i >= 64; i+=64) {
        __m512i v = _mm512_loadu_si512(src+i);
        __mmask64 controls = _mm512_cmplt_epu8_mask(v,_mm512_set1_epi8(32));
        __mmask64 punctuation = _kor_mask64(
            _mm512_cmpeq_epi8_mask(v,_mm512_set1_epi8(34)),
            _mm512_cmpeq_epi8_mask(v,_mm512_set1_epi8(92)));
        if (!_kortestz_mask64_u8(controls,punctuation)) break;
    }
    return i;
}
#endif

static VEC int
long_ascii(Transform *t, unsigned path, const char *src, Py_ssize_t n)
{
    if (path == 1) return put_ascii(t,src,n);
    Py_ssize_t start = 0, i = 0;
    for (; n-i >= 64; i+=64) {
        __m512i v = _mm512_loadu_si512(src+i);
        uint64_t mask = filter_mask(v,path);
        if (mask == UINT64_MAX && path == 2 &&
            _mm512_cmpeq_epi8_mask(v,_mm512_set1_epi8(src[i])) == UINT64_MAX) {
            char hex[7];
            const char *pair = json_spelling((unsigned char)src[i],hex);
            if (pair && pair[1] && !pair[2]) {
                if (i > start && !put_ascii(t,src+start,i-start)) return 0;
                if (!repeat_pair(t,pair)) return 0;
                start = i+64;
                continue;
            }
        }
        while (mask) {
            Py_ssize_t j = i + __builtin_ctzll(mask);
            if (j > start && !put_ascii(t,src+start,j-start)) return 0;
            if (!expand_char(t,path,(unsigned char)src[j])) return 0;
            start = j+1;
            mask &= mask-1;
        }
    }
    for (; i<n; i++) {
        unsigned c = (unsigned char)src[i];
        if (!special_ascii(path,c)) continue;
        if (i > start && !put_ascii(t,src+start,i-start)) return 0;
        if (!expand_char(t,path,c)) return 0;
        start = i+1;
    }
    return start == n || put_ascii(t,src+start,n-start);
}

/* A single JSON layer can reuse the v5 block encoder for the
   remaining bytes, starting at the first block with an escape. */
static VEC int
json_remainder(Transform *t, const char *src, Py_ssize_t n)
{
    const uint8_t *p = (const uint8_t *)src;
    if (!t->out.data) {
        Py_ssize_t length = n;
        for (Py_ssize_t i=0; i<n; i+=64) {
            __m512i v = n-i >= 64 ? _mm512_loadu_si512(p+i) :
                _mm512_mask_loadu_epi8(_mm512_set1_epi8(65),(UINT64_C(1)<<(n-i))-1,p+i);
            uint64_t named, hex;
            classify(v,0,&named,&hex);
            length += _mm_popcnt_u64(named) + 5*_mm_popcnt_u64(hex);
        }
        return reserve(&t->size,length) == 0;
    }
    /* The immutable source and exact sizing pass guarantee capacity. */
    t->out.at = replay(t->out.data,t->out.at,p,n,u8actions,NULL);
    return t->out.at <= t->size.size;
}

static inline int
filtered_ascii(Transform *t, unsigned path, const char *src, Py_ssize_t n)
{
    if (path == 1) return put_ascii(t,src,n);
    if (n >= 64 && !(path & (path-1))) {
        Py_ssize_t plain = json_prefix(src,n);
        if (plain && !put_ascii(t,src,plain)) return 0;
        if (plain == n) return 1;
        src += plain;
        n -= plain;
        if (path == 2 && n >= 64 && n <= PY_SSIZE_T_MAX/6 &&
            (!t->out.data || t->out.kind == 1)) {
            return json_remainder(t,src,n);
        }
    }
    if (n >= 64) return long_ascii(t,path,src,n);
    Py_ssize_t start = 0;
    for (Py_ssize_t i=0; i<n; i++) {
        unsigned c = (unsigned char)src[i];
        if (!special_ascii(path,c)) continue;
        if (i > start && !put_ascii(t,src+start,i-start)) return 0;
        if (!expand_char(t,path,c)) return 0;
        start = i+1;
    }
    return start == n || put_ascii(t,src+start,n-start);
}

/* A supplementary scalar is unaffected by either escape operation. */
static VEC int
supplementary_only(const Py_UCS4 *src, Py_ssize_t n)
{
    Py_ssize_t i = 0;
    for (; n-i>=16; i+=16) {
        __m512i block = _mm512_loadu_si512(src+i);
        if (_mm512_cmplt_epu32_mask(block,_mm512_set1_epi32(65536))) return 0;
    }
    for (;i<n;i++) if (src[i] < 65536) return 0;
    return 1;
}

static int
filtered_string(Transform *t, unsigned path, PyObject *s, Py_ssize_t trim)
{
    if (!PyUnicode_CheckExact(s)) return 0;
    Py_ssize_t end = PyUnicode_GET_LENGTH(s)-trim;
    if (end <= trim) return 1;
    if (PyUnicode_IS_ASCII(s)) {
        return filtered_ascii(t,path,(const char *)PyUnicode_DATA(s)+trim,end-trim);
    }
    int kind = PyUnicode_KIND(s);
    void *data = PyUnicode_DATA(s);
    Py_ssize_t n = end-trim;
    if (kind==4 && n >= 16 && (!t->utf8 || trim==1) &&
        supplementary_only(PyUnicode_4BYTE_DATA(s)+trim,n)) {
        if (n > PY_SSIZE_T_MAX/4) return 0;
        Py_ssize_t count = t->utf8 ? n*4 : n;
        if (!t->out.data) {
            t->size.maximum = 0x10ffff;
            return reserve(&t->size,count) == 0;
        }
        if (count > t->size.size-t->out.at) return 0;
        if (t->utf8) {
            if (dense_utf8(s,(unsigned char *)t->out.data+t->out.at) != count) return 0;
        }
        else {
            memcpy((Py_UCS4 *)t->out.data+t->out.at,PyUnicode_4BYTE_DATA(s)+trim,n*4);
        }
        t->out.at += count;
        return 1;
    }
    for (Py_ssize_t i=trim; i<end; i++) {
        Py_UCS4 c = PyUnicode_READ(kind,data,i);
        if (c < 128 && path != 1 && special_ascii(path,c)) {
            if (!expand_char(t,path,c)) return 0;
            continue;
        }
        int width = t->utf8 ? 1+(c>=128)+(c>=2048)+(c>=65536) : 1;
        if (!t->out.data) {
            if (t->utf8 && Py_UNICODE_IS_SURROGATE(c)) return 0;
            t->size.maximum = Py_MAX(t->size.maximum,c);
            if (reserve(&t->size,width) < 0) return 0;
        }
        else {
            if (width > t->size.size-t->out.at) return 0;
            if (width == 1) {
                PyUnicode_WRITE(t->out.kind,t->out.data,t->out.at++,c);
            }
            else {
                Run one = {.text=s,.start=i,.length=1};
                emit(&t->out,&one,0);
            }
        }
    }
    return 1;
}

#define RAW(t,s) put_ascii(t,s,sizeof(s)-1)
/* Fixed table markup needs escaping only if there is an HTML ancestor. */
#define THROUGH(t,p,s) (((p) & ((p)-1)) ? filtered_ascii(t,p,s,sizeof(s)-1) : RAW(t,s))

/* Exact JSON scalars and containers. Only string data and JSON quote
   punctuation require filtering. Decimal spellings are invariant. */
static inline int
quote_mark(Transform *t, unsigned path)
{
    /* JSON syntax quotes and data quotes alternate for nested JSON.
       Keep the common delimiter out of the data cache. */
    if (path == 2) return put_ascii(t, "\\\"", 2);
    if (path == 1) return put_ascii(t, "\"", 1);
    return expand_char(t,path,'"');
}

static int
filtered_json(Transform *t, unsigned path, PyObject *v, int depth, int key)
{
    if (PyUnicode_CheckExact(v)) {
        return quote_mark(t,path) && filtered_string(t,path<<1,v,0)
               && quote_mark(t,path);
    }
    int dict = PyDict_CheckExact(v);
    if (dict || PyList_CheckExact(v) || PyTuple_CheckExact(v)) {
        if (key || depth >= NP_DEPTH) return 0;
        for (int i=0; i<depth; i++) if (t->active[i] == v) return 0;
        t->active[depth] = v;
        if (dict) {
            if (!RAW(t,"{")) return 0;
            PyObject *k, *item;
            Py_ssize_t pos = 0;
            int first = 1;
            while (PyDict_Next(v,&pos,&k,&item)) {
                if (!first && !RAW(t,", ")) return 0;
                first = 0;
                if (!filtered_json(t,path,k,depth+1,1) || !RAW(t,": ") ||
                    !filtered_json(t,path,item,depth+1,0)) return 0;
            }
            return RAW(t,"}");
        }
        if (!RAW(t,"[")) return 0;
        for (Py_ssize_t i=0; i<PySequence_Fast_GET_SIZE(v); i++) {
            if (i && !RAW(t,", ")) return 0;
            if (!filtered_json(t,path,PySequence_Fast_GET_ITEM(v,i),depth+1,0)) return 0;
        }
        return RAW(t,"]");
    }
    if (key && !quote_mark(t,path)) return 0;
    int ok;
    if (v == Py_None) ok = RAW(t,"null");
    else if (v == Py_True) ok = RAW(t,"true");
    else if (v == Py_False) ok = RAW(t,"false");
    else if (PyLong_CheckExact(v) && _PyLong_NumBits(v) <= 64) {
        PyLongObject *x = (PyLongObject *)v;
        uint64_t mag = scalar_wide(x);
        int len = wide_digits(mag) + _PyLong_IsNegative(x);
        Py_UCS1 digits[21];
        if (t->out.data) {
            digits[0] = '-';
            write_wide(digits+len,mag);
        }
        ok = put_ascii(t,(char *)digits,len);
    }
    else if (PyFloat_CheckExact(v)) {
        char digits[32];
        int n = json_decimal(PyFloat_AS_DOUBLE(v), t->out.data ? digits : NULL);
        ok = put_ascii(t,digits,n);
    }
    else return 0;
    return ok && (!key || quote_mark(t,path));
}

static int
filtered_table(Transform *t, unsigned path, PyObject *rows)
{
    if (!THROUGH(t,path,"<table>")) return 0;
    for (Py_ssize_t i=0; i<PyTuple_GET_SIZE(rows); i++) {
        PyObject *row = PyTuple_GET_ITEM(rows,i);
        Run r;
        if (!PyTuple_CheckExact(row) || PyTuple_GET_SIZE(row)!=2 ||
            !PyLong_CheckExact(PyTuple_GET_ITEM(row,0)) ||
            !decimal(&r,PyTuple_GET_ITEM(row,0))) return 0;
        if (!THROUGH(t,path,"<tr><td>") ||
            !put_ascii(t,r.number+sizeof(r.number)-r.digits,r.digits) ||
            !THROUGH(t,path,"</td><td>") ||
            !filtered_string(t,(path<<1)|1,PyTuple_GET_ITEM(row,1),0) ||
            !THROUGH(t,path,"</td></tr>")) return 0;
    }
    return THROUGH(t,path,"</table>");
}

/* These filters never contract a scalar or substitute without growth.
   For exact ASCII inputs an unchanged length proves identity for either
   destination. Keep at most 64 proofs in an existing union member. */
static int
filtered_slices(Transform *t, unsigned path, Instruction *ins)
{
    PyObject *src = ins->source;
    Py_ssize_t n = PyTuple_GET_SIZE(src);
    Py_ssize_t group = n/64 + (n%64 != 0);
    PyObject *last_clean = NULL;
    if (!t->out.data) ins->state.clean_groups = 0;
    for (Py_ssize_t i=0, bit=0; i<n; bit++) {
        Py_ssize_t end = i + Py_MIN(group,n-i);
        uint64_t mask = UINT64_C(1) << bit;
        if (t->out.data && (ins->state.clean_groups & mask)) {
            for (; i<end; i++) {
                PyObject *s = PyTuple_GET_ITEM(src,i);
                Py_ssize_t len = PyUnicode_GET_LENGTH(s)-2;
                if (len > 0 && !put_ascii(t,(const char *)PyUnicode_DATA(s)+1,len)) return 0;
            }
            continue;
        }
        int clean = !t->out.data;
        for (; i<end; i++) {
            PyObject *s = PyTuple_GET_ITEM(src,i);
            if (s == last_clean) {
                if (reserve(&t->size,Py_MAX(0,PyUnicode_GET_LENGTH(s)-2)) < 0) return 0;
                continue;
            }
            Py_ssize_t before = t->size.size;
            if (!filtered_string(t,path,s,1)) return 0;
            if (!t->out.data && PyUnicode_IS_ASCII(s) &&
                t->size.size-before == Py_MAX(0,PyUnicode_GET_LENGTH(s)-2)) {
                last_clean = s;
            }
            else clean = 0;
        }
        if (clean) ins->state.clean_groups |= mask;
    }
    return 1;
}

static int
walk_filters(Transform *t, Instruction *code, Py_ssize_t n)
{
    unsigned path = 1;
    for (Py_ssize_t i=0; i<n; i++) {
        PyObject *src = code[i].source;
        switch (code[i].op) {
        case OPEN_JSON:
        case OPEN_HTML:
            if (path >= (1u << FILTER_LIMIT)) return 0;
            if (code[i].op == OPEN_JSON && !quote_mark(t,path)) return 0;
            path = (path<<1) | (code[i].op == OPEN_HTML);
            break;
        case CLOSE_FILTER:
            if (path == 1) {
                PyErr_SetString(PyExc_ValueError,"unmatched transform end");
                return 0;
            }
            if (!(path&1) && !expand_char(t,path>>1,'"')) return 0;
            path >>= 1;
            break;
        case TEXT: {
            if (t->out.data && code[i].state.clean_groups) {
                if (!put_ascii(t,PyUnicode_DATA(src),PyUnicode_GET_LENGTH(src))) return 0;
                break;
            }
            Py_ssize_t before = t->size.size;
            if (!filtered_string(t,path,src,0)) return 0;
            if (!t->out.data) {
                code[i].state.clean_groups = PyUnicode_IS_ASCII(src) &&
                    t->size.size-before == PyUnicode_GET_LENGTH(src);
            }
            break;
        }
        case FORMAT_DECIMAL:
        case FORMAT_FLOAT:
            if (!t->out.data) {
                if (reserve(&t->size, code[i].length) < 0) return 0;
            }
            else {
                if (code[i].length > t->size.size - t->out.at) return 0;
                weave_number(&code[i], &t->out);
            }
            break;
        case FIXED_POINT:
            if (!put_ascii(t, code[i].state.ascii, code[i].length)) return 0;
            break;
        case STATIC_ASCII:
            if (!filtered_ascii(t,path,code[i].state.ascii,code[i].length)) return 0;
            break;
        case SLICES:
            if (!filtered_slices(t,path,&code[i])) return 0;
            break;
        case TABLE:
            if (!filtered_table(t,path,src)) return 0;
            break;
        case JSON_VALUE:
            if (!filtered_json(t,path,src,0,0)) return 0;
            break;
        default: return 0;
        }
    }
    if (path != 1) {
        PyErr_SetString(PyExc_ValueError,"unclosed transform");
        return 0;
    }
    return 1;
}

static PyObject *
transformed_result(Instruction *code, Py_ssize_t n, int bytes)
{
    Transform t = {.size.maximum=127,.utf8=bytes};
    if (!walk_filters(&t,code,n)) {
        if (PyErr_Occurred()) return NULL;
        Py_RETURN_NONE;
    }
    PyObject *result = bytes ? PyBytes_FromStringAndSize(NULL,t.size.size)
                             : PyUnicode_New(t.size.size,t.size.maximum);
    if (!result) return NULL;
    t.out = (Output){bytes ? (void *)PyBytes_AS_STRING(result) : PyUnicode_DATA(result),
                     bytes ? 1 : PyUnicode_KIND(result),bytes,0};
    if (!walk_filters(&t,code,n) || t.out.at != t.size.size) {
        Py_DECREF(result);
        if (!PyErr_Occurred()) PyErr_SetString(PyExc_SystemError,"transform size mismatch");
        return NULL;
    }
    return result;
}
#undef RAW
#undef THROUGH
