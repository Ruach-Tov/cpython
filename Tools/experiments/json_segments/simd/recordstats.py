import collections,csv,random,statistics as st,sys
r=random.Random(92)
for path in sys.argv[1:]:
    data=collections.defaultdict(list)
    with open(path) as f:
        rows=csv.DictReader(f)
        _,_,ref,*names=rows.fieldnames
        if 'cache' in names and 'pad2688' in names:
            names.append('pad2688/cache')
        for row in rows:data[row['case']].append(row)
    print(path,ref,*names)
    for case,blocks in data.items():
        out=[]
        for name in names:
            num, _, den = name.partition('/')
            ratios=[100*(float(b[num])/float(b[den or ref])-1) for b in blocks]
            bs=sorted(st.median(r.choices(ratios,k=len(blocks))) for _ in range(2000))
            out.append('%.1f [%.1f,%.1f]'%(st.median(ratios),bs[50],bs[1949]))
        print(case,*out)
