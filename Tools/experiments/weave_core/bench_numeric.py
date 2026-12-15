"""Warm per-row policy costs. Outputs differ deliberately between policies."""
import statistics
import time
from weave import compile_numeric

rows = [dict(x=s,y='0.2') for s in
        ('1.2300','1e3','9007199254740993','0.10000000000000001')]*256
print('expression,destination,policy,ns_per_row')
for expr, dest in [('str(float(x))','str'),('float(x)','json'),('float(x)','csv'),
                   ('float(x)','float32'),('float(x)+float(y)','str')]:
    policies = ['python','preserve','exact']
    plans = [compile_numeric(expr, destination=dest, policy=p) for p in policies]
    times = [[] for _ in plans]
    for i in range(12):
        for j in range(3):
            k = (i+j)%3
            fn = plans[k]
            start = time.process_time_ns()
            values = [fn(row) for row in rows]
            elapsed = time.process_time_ns()-start
            if i >= 3:
                times[k].append(elapsed/len(rows))
            assert len(values)==len(rows)
    for policy, samples in zip(policies,times):
        print(expr,dest,policy,round(statistics.median(samples)),sep=',')
