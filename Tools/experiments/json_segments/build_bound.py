"""Build a benchmark-only upper-bound variant of the compatibility encoder."""
from pathlib import Path
from build_compat import build

s = Path('final312.c').read_text()
# The first large escaped value arms the policy, as in the exact build.
# Subsequent large exact strings can bypass both validation and sizing.
needle = '    if (writer->last_escape == pystr) {'
assert s.count(needle) == 2
s = s.replace(needle, '''    if (writer->seen_escape && PyUnicode_CheckExact(pystr) &&
        input_chars >= JSON_LEAF_MIN) {
        int expansion = writer->ascii_only &&
            PyUnicode_KIND(pystr) == PyUnicode_4BYTE_KIND ? 12 : 6;
        if (input_chars <= (PY_SSIZE_T_MAX - 2) / expansion) {
            return json_writer_leaf(writer, pystr, input_chars * expansion + 2);
        }
    }
''' + needle)
s = s.replace('Py_ssize_t offset = 0;', 'Py_ssize_t offset = 0, emitted = 0;')
s = s.replace('part.escaped_size * width);', 'emitted * width);')
s = s.replace('pos += part.escaped_size;', 'pos += emitted;')
s = s.replace('assert(pos - offset == part.escaped_size);', '''
            emitted = pos - offset;
            assert(emitted <= part.escaped_size);''')
s = s.replace('    assert(pos == size);', '''    assert(pos <= size);
    if (pos < size && PyUnicode_Resize(&result, pos) < 0) {
        Py_DECREF(result);
        return NULL;
    }''')
assert 'emitted * width' in s and 'pos += emitted;' in s
assert 'PyUnicode_Resize(&result, pos)' in s
build('bound', s)
