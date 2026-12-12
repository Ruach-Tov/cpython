#include "Python.h"
#include <string.h>
extern int json_decimal(double, char *);
// Scalar control for the isolated test, with the usual two-byte separator.
size_t scalar_objects(PyObject **items,Py_ssize_t n,char *out,const char *sep,size_t nsep)
{
    char *start=out,*previous=out;
    for (Py_ssize_t i=0;i<n;i++) {
        if (i) {
            if (nsep==2) memcpy(out,sep,2);
            else memcpy(out,sep,nsep);
            out+=nsep;
        }
        char *here=out;
        if (i && items[i]==items[i-1]) {
            size_t len=(size_t)(out-previous)-nsep;
            memcpy(out,previous,len);
            out+=len;
        }
        else out+=json_decimal(PyFloat_AS_DOUBLE(items[i]),out);
        previous=here;
    }
    return out-start;
}
