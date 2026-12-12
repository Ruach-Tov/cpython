// Experimental C++17 bridge. No C++ objects cross the extension boundary.
// Ask for a shortest scientific mantissa, then apply Python's layout rules.
// With a null destination only compute the final width.
#include <charconv>
#include <cmath>
#include <cstring>
#include <cstdlib>

extern "C" int json_decimal(double value, char *out) noexcept
{
    if (!std::isfinite(value)) {
        const char *word = std::isnan(value) ? "NaN" :
                           value < 0 ? "-Infinity" : "Infinity";
        int size = std::strlen(word);
        if (out) std::memcpy(out, word, size);
        return size;
    }

    const int negative = std::signbit(value);
    char buf[32];
    auto r = std::to_chars(buf, buf+sizeof(buf), std::fabs(value),
                           std::chars_format::scientific);
    // A binary64 needs at most 17 significant digits and a signed
    // three-digit exponent, well within this fixed local buffer.
    if (r.ec != std::errc{}) std::abort();
    char *e = buf + 1;
    while (*e != 'e') ++e;
    int exponent = 0;
    for (char *p = e+2; p < r.ptr; ++p)
        exponent = exponent*10 + (*p-'0');
    if (e[1] == '-') exponent = -exponent;
    if (negative && out) *out++ = '-';
    if (exponent < -4 || exponent >= 16) {
        if (out) std::memcpy(out, buf, r.ptr-buf);
        return negative + (r.ptr-buf);
    }

    const int digits = e == buf+1 ? 1 : int(e-buf)-1;
    const int point = exponent+1;
    int width = point <= 0 ? 2-point+digits :
                point >= digits ? point+2 : digits+1;
    if (!out) return negative+width;
    if (digits > 1) std::memmove(buf+1, buf+2, digits-1);
    if (point <= 0) {
        *out++ = '0';
        *out++ = '.';
        std::memset(out, '0', -point);
        std::memcpy(out-point, buf, digits);
    }
    else if (point >= digits) {
        std::memcpy(out, buf, digits);
        std::memset(out+digits, '0', point-digits);
        std::memcpy(out+point, ".0", 2);
    }
    else {
        std::memcpy(out, buf, point);
        out[point] = '.';
        std::memcpy(out+point+1, buf+point, digits-point);
    }
    return negative+width;
}
