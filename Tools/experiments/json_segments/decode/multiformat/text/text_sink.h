/* Private ABI shared only by the two opt-in extensions. The descriptor
   and exact target type have static lifetime. No input pointer escapes.
   Return 1 for handled data, 0 for ordinary Unicode delivery. */
#define TEXT_SINK_NAME "_weave_formats._TEXT_V1"
typedef struct {
    PyTypeObject *type;
    int (*consume)(PyObject *, const char *, Py_ssize_t, int);
} TextSink;
