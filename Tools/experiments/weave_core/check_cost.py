"""Controlled timing and differential tests for the promotion observer."""
from unittest.mock import patch
from cost_plan import batch
from egraph_cases import fixtures
import expression_graph as graph
from verify_decimal import outcome


def run():
    count = 0
    for name,s,d,rows,_ in fixtures(False):
        for sink in ('str','json','csv','rational','float32','float64'):
            p = graph.compile_numeric(s,policy='exact',destination=sink)
            for size in (1,63,64,128,512):
                report = []
                actual = batch(s,d,rows[:size],destination=sink,report=report)
                assert actual==list(map(p,rows[:size]))
                count += size
                if name!='determinant':
                    assert not report[0].search_ns
        if name!='determinant':
            continue
        p = graph.compile_numeric(s,policy='exact')
        for bad in ({},dict(rows[0],a='-0'),dict(rows[0],b='bad'),
                    dict(rows[0],a='1e4097'),dict(rows[0],c='1_000')):
            for i in (0,15,17,511):
                data = rows.copy()
                data[i] = bad
                assert outcome(lambda x:batch(s,d,x),data)==outcome(lambda x:list(map(p,x)),data)
        for interval,reason in [(100,'observe'),(200000,'selected')]:
            note = []
            with patch('cost_plan.thread_time_ns',side_effect=range(0,1000*interval,interval)):
                assert batch(s,d,rows,report=note)==list(map(p,rows))
            assert note[0].reason==reason
        # A late sample must never invoke user code or change the first exception.
        class Trap(dict):
            def get(self, *args):
                raise AssertionError("untrusted mapping lookup")
        future = rows[:16]+[Trap(r) for r in rows[16:]]
        future[16] = {}
        with patch("cost_plan.thread_time_ns",side_effect=range(0,100000000,200000)):
            assert outcome(lambda x:batch(s,d,x),future)==outcome(lambda x:list(map(p,x)),future)
        note = []
        with patch("cost_plan.thread_time_ns",side_effect=range(0,100000000,200000)):
            batch(s,d,rows[:16]+[dict(rows[0],b="10000",c="10000")]*496,report=note)
        assert note[0].vetoes and not note[0].search_ns
        for data in ([],iter(rows),tuple(rows)):
            assert batch(s,d,data)==([] if type(data) is list else list(map(p,rows)))
        assert batch(s,{},rows)==list(map(p,rows))
    print(count,'row comparisons passed')


if __name__=='__main__':
    run()
