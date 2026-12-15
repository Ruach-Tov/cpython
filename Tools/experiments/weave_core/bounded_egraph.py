"""Offline polynomial search. E-class membership alone never licenses execution."""
from dataclasses import dataclass
from itertools import product

from equality_lab import EGraph
import expression_graph as graph
from numeric_prover import Fact, NATIVE, UNKNOWN, analyze, prove


class Search(EGraph):
    def close(self, dag, rounds=8, matches=12000):
        ids = []
        for op,*args in dag.nodes:
            if op not in ('FLOAT','ADD','MUL'):
                raise ValueError('unsupported operator')
            node = (op,*args) if op=='FLOAT' else (op,*(ids[i] for i in args))
            ids.append(self.add(node))
        root = ids[-1]
        reason = 'rounds'
        try:
            for iteration in range(1,rounds+1):
                before = tuple(self.parent)
                groups = self.classes()
                for i,nodes in groups.items():
                    for op,*args in nodes:
                        if op=='FLOAT':
                            continue
                        a,b = args
                        self.merge(i,self.add((op,b,a)))
                        for inner,c,d in (v for v in groups[b] if v[0]!='FLOAT'):
                            matches -= 1
                            if matches < 0:
                                raise OverflowError('matches')
                            if inner==op:  # a op (c op d)
                                left = self.add((op,a,c))
                                self.merge(i,self.add((op,left,d)))
                            elif op=='MUL':
                                left = self.add(('MUL',a,c))
                                right = self.add(('MUL',a,d))
                                self.merge(i,self.add(('ADD',left,right)))
                            else:  # x*y + x*d
                                for u in groups[a]:
                                    matches -= 1
                                    if matches < 0:
                                        raise OverflowError('matches')
                                    if u[0]=='MUL' and u[1]==c:
                                        total = self.add(('ADD',u[2],d))
                                        self.merge(i,self.add(('MUL',c,total)))
                self.rebuild()
                if before==tuple(self.parent):
                    reason = 'fixed point'
                    break
        except OverflowError as exc:
            reason = str(exc)
            self.rebuild()  # Close congruence even on a partial round.
        return self.find(root),iteration,reason


@dataclass(frozen=True)
class Term:
    text: str
    fact: Fact
    words: int

    def rank(self):
        return ({NATIVE:0,UNKNOWN:1}.get(self.fact.status,2),self.words,self.text)


def extract(g,root,domains,width=4):
    """Retain at most width terms per class, never enumerate all trees."""
    groups = g.classes()
    cache = {}

    def visit(i):
        if i in cache:
            return cache[i]
        # In this grammar each child has strictly smaller total degree
        # summed over the expanded monomials, counting multiplicity.
        pool = {}
        for op,*args in groups[i]:
            if op=='FLOAT':
                text = f'float({args[0]})'
                pool[text] = Term(text,Fact.field(domains[args[0]]),1)
                continue
            sign = '+' if op=='ADD' else '*'
            for x,y in product(visit(args[0]),visit(args[1])):
                words = x.words+y.words+1
                if words>31:
                    continue
                left,right = sorted((x.text,y.text))
                text = f'({left}{sign}{right})'
                if text not in pool:
                    pool[text] = Term(text,x.fact.combine(op,y.fact),words)
        cache[i] = sorted(pool.values(),key=Term.rank)[:width]
        return cache[i]

    return visit(root)


@dataclass
class Report:
    plan: object
    reason: str
    rounds: int = 0
    nodes: int = 0
    classes: int = 0
    candidates: tuple = ()
    selected: str = ''


def search(source, domains, *, destination='str', limit=512, skip_native=False):
    original = graph.compile_numeric(source,policy='exact',destination=destination)
    fallback = Report(original,'unsupported')
    if not 1<=limit<=512 or len(original.code)>31:
        return fallback
    try:
        _,facts = analyze(original,domains)
        if skip_native and facts[-1].status==NATIVE:
            return Report(original,"already native")
        g = Search(limit)
        root,n,reason = g.close(graph.Graph.build(original.code))
        terms = extract(g,root,domains)
    except (KeyError,ValueError,OverflowError):
        return fallback
    report = Report(original,reason,n,len(g.parent),len(g.classes()),
                    tuple(t.text for t in terms))
    for t in terms:
        if t.fact.status!=NATIVE:
            continue
        # Independently reconstruct both formal polynomials and signed zeros.
        choice = prove(source,t.text,domains,destination=destination)
        if choice.selected:
            report.plan = choice
            report.selected = t.text
            break
    return report
