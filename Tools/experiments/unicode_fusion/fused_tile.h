/* One walk from owned ASCII slices to final dirty-block keys. At most
   FIELD_LIMIT/64 records per field. No allocation in the vector loop. */
static VEC int
size_tile(PyObject *src, Py_ssize_t first, Py_ssize_t end,
          Dirty64 *hits, Py_ssize_t *length)
{
    int used = 0;
    Py_ssize_t bytes = 0;
    for (Py_ssize_t i=first; i<end; i++) {
        PyObject *s = PyTuple_GET_ITEM(src,i);
        if (!PyUnicode_CheckExact(s) || !PyUnicode_IS_ASCII(s)) return -1;
        Py_ssize_t len = PyUnicode_GET_LENGTH(s)-2;
        if (len > FIELD_LIMIT) return -1;
        if (len <= 0) continue;
        bytes += len;
        const uint8_t *p = PyUnicode_1BYTE_DATA(s)+1;
        for (unsigned j=0; j<len; j+=64) {
            unsigned n = Py_MIN(len-j,64);
            __m512i x = _mm512_mask_loadu_epi8(_mm512_set1_epi8(65),
                                                _bzhi_u64(~0ULL,n),p+j);
            __mmask64 low = _mm512_cmplt_epu8_mask(x,_mm512_set1_epi8(32));
            __mmask64 punct = _kor_mask64(
                _mm512_cmpeq_epi8_mask(x,_mm512_set1_epi8(34)),
                _mm512_cmpeq_epi8_mask(x,_mm512_set1_epi8(92)));
            uint64_t mask = _kor_mask64(low,punct);
            if (!mask) continue;
            __mmask64 named = _mm512_cmplt_epu8_mask(
                _mm512_sub_epi8(x,_mm512_set1_epi8(8)),_mm512_set1_epi8(6));
            named &= ~_mm512_cmpeq_epi8_mask(x,_mm512_set1_epi8(11));
            uint64_t hex = low & ~named;
            bytes += _mm_popcnt_u64(mask) + 4*_mm_popcnt_u64(hex);
            uint64_t key = ((uint64_t)i<<3) | ((j/64)<<1) | (hex != 0);
            hits[used++] = (Dirty64){key,mask};
        }
    }
    /* bytes <= 64 fields * 256 bytes * 6. Commit only complete tiles. */
    if (bytes > PY_SSIZE_T_MAX-*length) return -1;
    *length += bytes;
    return used;
}
