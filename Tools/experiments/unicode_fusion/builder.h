#ifndef UNICODE_FUSION_BUILDER_H
#define UNICODE_FUSION_BUILDER_H
#include <Python.h>

/* Private GIL-only API. The builder is valid only during its callback.
   Producers pass borrowed references. Each append and the callback return
   1 for success, 0 to decline the entire plan or -1 with an exception.
   Propagate any failure immediately. No output escapes on failure. */
typedef struct FusionBuilder FusionBuilder;
/* Immutable module-owned defaults, valid for the duration of fusion_build. */
typedef struct {
    PyObject *item_separator;
    PyObject *key_separator;
} FusionDefaults;
typedef int (*FusionProducer)(FusionBuilder *, void *);

typedef enum {
    TEXT, SLICES, TABLE, JSON_VALUE, OPEN_JSON, OPEN_HTML, CLOSE_FILTER,
    FORMAT_DECIMAL, FORMAT_STRING, FORMAT_FLOAT
} FusionOp;

/* Decimal zero width 0..64, string space width -64..64 (negative
   means left aligned), float -1 for shortest or 0..17 fixed places. */
__attribute__((visibility("hidden")))
int fusion_field(FusionBuilder *, FusionOp, PyObject *, int);
__attribute__((visibility("hidden")))
int fusion_append(FusionBuilder *, FusionOp, PyObject *);
__attribute__((visibility("hidden")))
int fusion_ascii_static(FusionBuilder *, const char *, Py_ssize_t);
#define FUSION_LITERAL(b, s) fusion_ascii_static((b), "" s, sizeof(s)-1)

/* Markers delimit subprograms. Close the most recently opened filter. */
#define FUSION_BEGIN_JSON(b) fusion_append((b), OPEN_JSON, Py_None)
#define FUSION_BEGIN_HTML(b) fusion_append((b), OPEN_HTML, Py_None)
#define FUSION_END(b) fusion_append((b), CLOSE_FILTER, Py_None)

/* New reference to str or bytes. Py_None requests eager fallback.
   NULL propagates an exception. */
__attribute__((visibility("hidden")))
PyObject *fusion_build(const FusionDefaults *, int utf8, FusionProducer producer, void *context);
#endif
