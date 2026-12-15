"""Record exact results before optimizing. Run with the tagged algebra engine."""
from fractions import Fraction
import struct
from math_fixtures import fixtures
import algebra
import hashlib


def digest(results):
    return hashlib.sha256(repr(results).encode()).hexdigest()


def verify(plan, fixture):
    name,_,sink,rows,names,oracle = fixture
    actual = []
    for row in rows:
        expected = oracle(*(Fraction(row[k]) for k in names))
        result = plan(row)
        # These small dyadics are exactly representable in binary64.
        if sink == "float32":
            assert Fraction(float(expected)) == expected
            expected = struct.unpack("f",struct.pack("f",float(expected)))[0]
        assert Fraction(result) == expected, (name,row,result,expected)
        assert result == plan.reference(row)
        actual.append(result)
    return digest(actual)


if __name__ == '__main__':
    for held in (False,True):
        for case in fixtures(held):
            name,expr,sink,*_ = case
            p = algebra.compile_numeric(expr,policy='exact',destination=sink)
            print(verify(p,case),name)
