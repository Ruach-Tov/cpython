from unified import compile_plan

plan = compile_plan(
    dict(price=('order', 'price'), qty=('order', 'qty'), tax=('tax',)),
    'price*qty+tax', 'price*price', 'qty-tax',
)

examples = [
    (plan.json(), '[{"order":{"price":7,"qty":3},"tax":2}]'),
    (plan.csv(), 'order.price,order.qty,tax\n7,3,2\n'),
    (plan.xml(attributes=[('tax',)]),
     '<r><row tax="2"><order><price>7</price><qty>3</qty></order></row></r>'),
]

if __name__ == '__main__':
    for read, doc in examples:
        assert read.plan.program is plan.program
        assert read.native(doc) == (23, 49, 1)
        print(read(doc))
