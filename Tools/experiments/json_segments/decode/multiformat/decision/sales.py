"""Three independent consumers and a pair of complementary decisions."""
from unified import compile_plan

fields = {k: (k,) for k in ('price', 'quantity', 'sold', 'returned', 'available')}
totals = compile_plan(
    fields, 'price', 'price', 'quantity',
    where='lambda sold, returned, available: (sold, returned, available and not sold)',
)

if __name__ == '__main__':
    print(totals.decide({'sold': False}))
    print(totals.decide({'sold': False, 'returned': True, 'available': True}))
    read = totals.json()
    # A duplicate can reactivate a previously unnecessary price.
    assert read.native('[{"sold":false,"returned":false,"price":17,'
                       '"available":false,"returned":true}]') == (0, 17, 0)
    either = compile_plan(fields, 'price', 'price', where='lambda sold: (sold, not sold)')
    assert either.decide({}).required == {('price',)}
