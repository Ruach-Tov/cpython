from dictbench import *
rng=random.Random(716)
write=csv.writer(sys.stdout,lineterminator='\n').writerow
write(['cpu','case','stage','round',*mods])
for cpu in range(8,0,-1):
    os.sched_setaffinity(0,{cpu})
    for case in ('EMPTY','SIMPLE'):
        obj,n=getattr(b,case)
        data=[(obj,range(n))]
        for m in mods.values():
            select(m)
            b.bench_json_dumps(data)
        for i in range(30):
            order=rng.sample(list(mods),3) if i%3==0 else order[1:]+order[:1]
            row={}
            for k in order:
                select(mods[k])
                t=time.process_time_ns()
                b.bench_json_dumps(data)
                row[k]=(time.process_time_ns()-t)/n
            write([cpu,case,'dumps',i,*[round(row[k],2) for k in mods]])
        sys.stdout.flush()
