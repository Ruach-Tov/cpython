/* Format- and host-independent row program. Two-byte words are opcode,
   operand in wire order. Only LOAD takes an operand. Validate before use. */
#ifndef WEAVE_H
#define WEAVE_H
#include <stdint.h>
#include <stddef.h>
#include <string.h>

enum WeaveOp { W_LOAD = 1, W_ADD, W_SUB, W_MUL, W_SUM };
enum { W_LIMIT = 32 };
typedef struct {
    uint8_t code[2 * W_LIMIT];
    unsigned size, product;
} WeaveProgram;

static inline int
weave_compile(WeaveProgram *p, const uint8_t *code, size_t n)
{
    static const uint8_t product[] = {W_LOAD,0,W_LOAD,1,W_MUL,0,W_SUM,0};
    if (!n || n > sizeof(p->code) || n % 2) return 0;
    unsigned depth = 0, used = 0;
    for (size_t i = 0; i < n; i += 2) {
        unsigned op = code[i], arg = code[i+1];
        if (op == W_LOAD) {
            if (arg > 1) return 0;
            used |= 1u << arg;
            depth++;
        }
        else if (arg) return 0;
        else if (op == W_SUM) {
            if (i + 2 != n || depth != 1 || used != 3) return 0;
        }
        else if (op >= W_ADD && op <= W_MUL && depth >= 2) depth--;
        else return 0;
    }
    if (code[n-2] != W_SUM) return 0;
    memcpy(p->code, code, n);
    p->size = (unsigned)n;
    p->product = n == sizeof(product) && !memcmp(code, product, n);
    return 1;
}

/* Commit the new accumulator only after every operation has succeeded. */
static inline int
weave_row(const WeaveProgram *p, int64_t a, int64_t b, int64_t *total)
{
    int64_t x, next;
    if (p->product) {
        if (__builtin_mul_overflow(a, b, &x)) return 0;
    }
    else {
        int64_t stack[W_LIMIT];
        unsigned top = 0;
        for (unsigned i = 0; i + 2 < p->size; i += 2) {
            int op = p->code[i];
            if (op == W_LOAD) {
                stack[top++] = p->code[i+1] ? b : a;
                continue;
            }
            int64_t right = stack[--top], left = stack[top-1];
            if (op == W_ADD) {
                if (__builtin_add_overflow(left, right, &x)) return 0;
            }
            else if (op == W_SUB) {
                if (__builtin_sub_overflow(left, right, &x)) return 0;
            }
            else if (__builtin_mul_overflow(left, right, &x)) return 0;
            stack[top-1] = x;
        }
        x = stack[0];
    }
    if (__builtin_add_overflow(*total, x, &next)) return 0;
    *total = next;
    return 1;
}
#endif
