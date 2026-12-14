/* One bounded, invocation-local plan. The source graph owns every
 * borrowed pointer under the same GIL/no-callback rule as np_visit. */
#define RECORD_FIELDS 32
#define RECORD_SLOTS 8192
typedef struct {
    PyObject *sequence;
    Py_ssize_t width, count;
    unsigned short end[RECORD_FIELDS];
    unsigned char text[512];
    PyObject *values[];
} RecordPlan;
