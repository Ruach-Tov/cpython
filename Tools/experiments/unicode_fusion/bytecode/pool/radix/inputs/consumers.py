"""Static straight-line consumer distances on these specific stock kernels."""
import csv
import dis
import sys
from workloads import inputs

writer = csv.writer(sys.stdout, lineterminator='\n')
writer.writerow(['case', 'parsed_field', 'calls', 'consumer', 'intervening',
                 'arithmetic_steps_to_list'])
for name, n, fn in inputs():
    if name in ('schedule', 'json_score'):
        continue
    ops = list(dis.get_instructions(fn))
    assert 'WEAVE_PARSE' not in dis.opmap
    calls = [i for i, op in enumerate(ops) if op.opname == 'CALL'
             and any(x.opname == 'LOAD_GLOBAL' and x.argval == 'int'
                     for x in ops[max(0, i-5):i])]
    expected = ([3, 3, 1] if name.startswith('timestamp') else
                [0] if name in ('rendered', 'boxed') else [2, 1])
    assert len(calls) == len(expected), name
    for field, (pos, steps) in enumerate(zip(calls, expected, strict=True)):
        use = pos + 1
        while ops[use].opname in ('LOAD_SMALL_INT', 'LOAD_CONST'):
            use += 1
        op = ops[use]
        assert op.opname in ('BINARY_OP', 'LIST_APPEND', 'FORMAT_WITH_SPEC')
        # Verify the source-level path lengths above for these left-deep
        # expressions. Each subsequent arithmetic op uses the partial result
        # except for the independent minutes multiplication.
        end = next(i for i in range(use, len(ops)) if ops[i].opname == 'LIST_APPEND')
        remaining = sum(x.opname == 'BINARY_OP' and x.argrepr in ('*', '+')
                        for x in ops[use:end])
        assert remaining - int(field == 0 and name.startswith("timestamp")) == steps
        writer.writerow([name, field, n, op.argrepr if op.opname == 'BINARY_OP'
                         else op.opname, use-pos-1, steps])
