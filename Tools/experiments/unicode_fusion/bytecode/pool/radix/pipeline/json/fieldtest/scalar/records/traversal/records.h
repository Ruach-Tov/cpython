#include "pycore_dict.h"
#ifdef Py_GIL_DISABLED
#error "Guarded record traversal requires a GIL build"
#endif

/* Two 16-bit words per field, independent of the number of rows. */
#define RECORD_FIELDS 32
typedef struct {
    uint16_t slot;  /* physical entry or split value index */
    uint16_t end;   /* exclusive end of literal prefix */
} RecordOp;
typedef struct {
    PyObject *sequence;
    Py_ssize_t width, count;
    RecordOp op[RECORD_FIELDS];
    unsigned char text[512];
} RecordPlan;
