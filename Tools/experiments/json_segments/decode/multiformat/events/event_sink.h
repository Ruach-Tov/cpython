/* Private structural interface, independent of the V1 text descriptor.
   Functions have static lifetime. Only the target owns selector strings.
   Expat spans are valid only during the start callback. */
#define EVENT_SINK_NAME "_weave_formats._EVENTS_V1"
typedef struct {
    PyTypeObject *type;
    int (*prepare)(PyObject *);
    void (*start)(PyObject *, const char *, const char **);
    int (*end)(PyObject *);
} EventSink;
