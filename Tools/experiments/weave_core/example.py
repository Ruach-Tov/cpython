import weave
from fixtures import fixture

plan = weave.compile('quantity * price')
print(weave.explain(plan.bind('xml','csv')))
for src, data in fixture(2).items():
    for dst in weave.DESTINATIONS:
        binding = plan.bind(src, dst)
        assert binding.program is plan.program
        value = binding.native(data)
        assert value is not NotImplemented
        print(src, dst, repr(value.tolist() if dst == 'array' else value))
