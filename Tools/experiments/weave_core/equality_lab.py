"""Offline equality saturation for polynomials over Q. Never rewrites Python."""
from collections import defaultdict
from statistics import median
from time import process_time_ns
import os
import expression_graph as graph
from bench_algebra import time_plan

class EGraph:
    def __init__(self,limit=128):
        self.parent = []
        self.memo = {}
        self.limit = limit

    def find(self,i):
        while i != self.parent[i]:
            i = self.parent[i]
        return i

    def canonical(self,node):
        op,*args = node
        return node if op=='FLOAT' else (op,*map(self.find,args))

    def add(self,node):
        key = self.canonical(node)
        if key not in self.memo:
            i = len(self.parent)
            if i >= self.limit:
                raise OverflowError('e-node budget')
            self.parent.append(i)
            self.memo[key] = i
        return self.find(self.memo[key])

    def merge(self,i,j):
        a,b = sorted((self.find(i),self.find(j)))
        self.parent[b] = a

    def rebuild(self):
        while True:
            table = {}
            for node,i in self.memo.items():
                key = self.canonical(node)
                self.merge(i,table.setdefault(key,i))
            if len(table)==len(self.memo):
                self.memo = table
                return
            self.memo = table

    def classes(self):
        terms = defaultdict(list)
        for node,i in self.memo.items():
            terms[self.find(i)].append(node)
        return terms

    def saturate(self,dag):
        ids = []
        for op,*args in dag.nodes:
            if op not in ('FLOAT','MUL','ADD'):
                raise ValueError('positive polynomial grammar only')
            ids.append(self.add((op,*args) if op=='FLOAT' else (op,*(ids[i] for i in args))))
        for iteration in range(8):
            before = len(self.parent),tuple(self.parent)
            groups = self.classes()
            for root,nodes in groups.items():
                for op,*args in nodes:
                    if op=='FLOAT':
                        continue
                    a,b = args
                    self.merge(root,self.add((op,b,a)))
                    if op=='ADD':
                        for u in groups[a]:
                            for v in groups[b]:
                                if u[0]==v[0]=='MUL' and u[1]==v[1]:
                                    inner = self.add(('ADD',u[2],v[2]))
                                    self.merge(root,self.add(('MUL',u[1],inner)))
                    else:
                        for v in groups[b]:
                            if v[0]=='ADD':
                                left = self.add(('MUL',a,v[1]))
                                right = self.add(('MUL',a,v[2]))
                                self.merge(root,self.add(('ADD',left,right)))
            self.rebuild()
            if before == (len(self.parent),tuple(self.parent)):
                return self.find(ids[-1]),iteration+1
        raise OverflowError('round budget')

    def forms(self,root):
        groups = self.classes()
        cache = {}
        def visit(i):
            if i in cache:
                return cache[i]
            result = set()
            for op,*args in groups[i]:
                if op=='FLOAT':
                    result.add(f'float({args[0]})')
                    continue
                symbol = '+' if op=='ADD' else '*'
                for x in visit(args[0]):
                    for y in visit(args[1]):
                        a,b = sorted((x,y)) # quotient out commutative variants
                        result.add(f'({a}{symbol}{b})')
                        if len(result)>64:
                            raise OverflowError('extraction budget')
            cache[i] = result
            return result
        return sorted(visit(root))


def explore(dag):
    g = EGraph()
    root,rounds = g.saturate(dag)
    return g.forms(root),rounds,len(g.memo),len(g.classes())


if __name__=='__main__':
    from itertools import product
    source = 'float(a)*float(b)+float(c)*float(a)'
    compile_plan = lambda s: graph.compile_numeric(s,policy='exact')
    dag = graph.Graph.build(compile_plan(source).code)
    forms,rounds,nodes,classes = explore(dag)
    assert len(forms)==2
    times = []
    for _ in range(100):
        start = process_time_ns()
        explore(dag)
        times.append((process_time_ns()-start)/1000)
    print('rounds',rounds,'nodes',nodes,'classes',classes,'median us',median(times))
    plans = sorted(map(compile_plan,forms),key=lambda p:len(p.code))
    print('forms',forms)
    different = []
    for a,b,c in product(range(-4,5),repeat=3):
        r = dict(a=str(a),b=str(b),c=str(c))
        values = [p(r) for p in plans]
        assert all(v==f'{a*(b+c)}.0' or (v=='-0.0' and a*(b+c)==0) for v in values)
        if values[0]!=values[1]:
            different.append((a,b,c,values))
    assert different
    print('signed zero differences',len(different),'of 729. Example',different[0])
    cpus = sorted(os.sched_getaffinity(0))[:4]
    for name,rows in [
        ('products overflow',[dict(a=str(10**16+1),b=str(9999+i),c=str(-9998-i)) for i in range(512)]),
        ('sum overflows',[dict(a='2',b=str(5*10**18),c=str(5*10**18+5+10*i)) for i in range(512)])]:
        assert list(map(plans[0],rows))==list(map(plans[1],rows))==list(map(plans[0].reference,rows))
        counts = [sum(p.probe(r)[0]=='promote' for r in rows) for p in plans]
        times = []
        for cpu in cpus:
            os.sched_setaffinity(0,{cpu})
            for p in plans:
                time_plan(p,rows)
            for k in range(6):
                step = -1 if k%2 else 1
                times.append([time_plan(p,rows) for p in plans[::step]][::step])
        print(name,'factored and expanded promotions',counts,'median ns',
              [round(median(t)) for t in zip(*times)])
