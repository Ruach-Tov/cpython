import reservationbuild as b
s=b.src
i=s.index('static inline int\njson_clean_ascii(')
j=s.index('static int\nwrite_escaped_ascii',i)
s=s[:s.rfind('//',0,s.rfind('//',0,i))]+s[j:]
s=s.replace('    int plan_first;', '''    int plan_first;
    Py_ssize_t first_size;  // One-shot handoff under the sequence lock.''')
i=s.index('        PyUnicode_GET_LENGTH(sample) >= 128')
j=s.index('    Py_ssize_t sep =',i)
s=s[:i]+'''        PyUnicode_GET_LENGTH(sample) >= 128) {
        Py_ssize_t len = PyUnicode_GET_LENGTH(sample);
        if (len > (PY_SSIZE_T_MAX - 2) / 6) return;
        // The next item is this exact ASCII str. No callbacks between
        // reservation and the first fast string write. Keep pending masks.
        writer->plan_first = len >= FIRST_MIN;
        writer->first_size = vsize(writer, PyUnicode_1BYTE_DATA(sample),
                                   len, ascii_only);
        if (writer->first_size != len + 2) return;
    }
'''+s[j:]
key='    writer->pending=0;\n    if (writer->last_escape == pystr)'
assert s.count(key)==2
s=s.replace(key,'''    Py_ssize_t presized = writer->first_size;
    if (presized) {
        writer->first_size = 0;
        assert(PyUnicode_CheckExact(pystr) && PyUnicode_IS_ASCII(pystr));
    }
    else {
        writer->pending = 0;
    }
    if (writer->last_escape == pystr)''')
s=s.replace('    if (clean) {\n        output_size = input_chars + 2;', '''    if (presized) {
        output_size = presized;
    }
    else if (clean) {
        output_size = input_chars + 2;''')
s=s.replace('Py_ssize_t output_size = clean ?', 'Py_ssize_t output_size = presized ? presized : clean ?')
assert s.count('output_size = presized')==2
b.src=s
b.build('memo',128,32,0)
