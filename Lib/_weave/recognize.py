"""Normalize a restricted exact permutation statistic by binding role."""
import ast
from itertools import count


class Declined(Exception):
    pass


def check(condition):
    if not condition:
        raise Declined


def name(node):
    check(isinstance(node, ast.Name))
    return node.id


def zero(node):
    return isinstance(node, ast.Constant) and type(node.value) is int and node.value == 0


def increment(stmt, target):
    """Return the independent contribution. Reject other loop-carried state."""
    if isinstance(stmt, ast.AugAssign):
        check(name(stmt.target) == target and isinstance(stmt.op, ast.Add))
        return stmt.value
    check(isinstance(stmt, ast.Assign) and len(stmt.targets) == 1
          and name(stmt.targets[0]) == target)
    rhs = stmt.value
    check(isinstance(rhs, ast.BinOp) and isinstance(rhs.op, ast.Add))
    for ref, term in ((rhs.left, rhs.right), (rhs.right, rhs.left)):
        if isinstance(ref, ast.Name) and ref.id == target:
            return term
    raise Declined


class Bindings:
    """User names never appear in generated code. Each local is bound once."""
    known = {'permutations', 'factorial', 'Fraction', 'sum', 'range', 'max', 'len'}

    def __init__(self, fn):
        self.fresh = count()
        self.used = set(self.known)
        check(fn.name not in self.known)
        self.used.add(fn.name)
        self.aliases = {k: k for k in self.known}
        self.denominators = set()
        self.values = {}
        self.acc = {}
        self.matrix = self.bind(fn.args.args[0].arg)
        self.values[self.matrix] = 'a'

    def bind(self, label):
        check(label not in self.used)
        self.used.add(label)
        return label

    def call(self, node, operation, arity=1):
        return (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and self.aliases.get(node.func.id) == operation
                and not node.keywords and len(node.args) == arity)

    def denominator(self, node):
        return (isinstance(node, ast.Name) and node.id in self.denominators
                or self.call(node, 'factorial') and name(node.args[0]) == self.size)

    def prelude(self, stmts):
        self.size = None
        for stmt in stmts:
            check(isinstance(stmt, ast.Assign))
            v = stmt.value
            for t in stmt.targets:
                label = self.bind(name(t))
                if isinstance(v, ast.Name) and v.id in self.aliases:
                    self.aliases[label] = self.aliases[v.id]
                elif self.call(v, 'len'):
                    check(self.size is None and name(v.args[0]) == self.matrix)
                    self.size = label
                    self.values[label] = 'n'
                elif zero(v):
                    self.acc[label] = f's{len(self.acc)}'
                elif self.size and self.denominator(v):
                    self.denominators.add(label)
                else:
                    raise Declined
        check(self.size and self.acc)

    def span(self, node, env):
        check(self.call(node, 'range'))
        return 'range(' + self.expr(node.args[0], env) + ')'

    def expr(self, v, env):
        if isinstance(v, ast.Constant) and type(v.value) is int:
            return str(v.value)
        if isinstance(v, ast.Name):
            check(v.id in env)
            return env[v.id]
        if isinstance(v, ast.BinOp):
            op = {ast.Add: '+', ast.Mult: '*', ast.Pow: '**',
                  ast.FloorDiv: '//', ast.Mod: '%'}.get(type(v.op))
            check(op)
            return f'({self.expr(v.left, env)} {op} {self.expr(v.right, env)})'
        if isinstance(v, ast.Subscript):
            if isinstance(v.value, ast.Subscript):
                check(name(v.value.value) == self.matrix)
                return f'a[{self.expr(v.value.slice, env)}][{self.expr(v.slice, env)}]'
            check(name(v.value) == self.order)
            return f'p[{self.expr(v.slice, env)}]'
        if self.call(v, 'max', 2):
            return f'max({self.expr(v.args[0], env)}, {self.expr(v.args[1], env)})'
        check(self.call(v, 'sum'))
        gen = v.args[0]
        check(isinstance(gen, (ast.GeneratorExp, ast.ListComp)))
        scope = env.copy()
        clauses = []
        for g in gen.generators:
            check(not g.ifs and not g.is_async)
            key = name(g.target)
            check(key not in self.used and key not in scope)
            span = self.span(g.iter, scope)
            var = f'i{next(self.fresh)}'
            scope[key] = var
            clauses.append(f' for {var} in {span}')
        return 'sum(' + self.expr(gen.elt, scope) + ''.join(clauses) + ')'

    def inner(self, loop, scratch):
        check(not loop.orelse and len(loop.body) in (1, 2))
        scope = self.values.copy()
        key = self.bind(name(loop.target))
        var = f'i{next(self.fresh)}'
        span = self.span(loop.iter, scope)
        scope[key] = var
        if len(loop.body) == 2:
            tmp = loop.body[0]
            check(isinstance(tmp, ast.Assign) and len(tmp.targets) == 1)
            local = self.bind(name(tmp.targets[0]))
            term = increment(loop.body[-1], scratch)
            check(name(term) == local)
            term = tmp.value
        else:
            term = increment(loop.body[0], scratch)
        return f'sum({self.expr(term, scope)} for {var} in {span})'

    def body(self, loop):
        check(not loop.orelse and self.call(loop.iter, 'permutations'))
        domain = loop.iter.args[0]
        check(self.call(domain, 'range') and name(domain.args[0]) == self.size)
        self.order = self.bind(name(loop.target))
        lines = []
        stmts = iter(loop.body)
        for stmt in stmts:
            if isinstance(stmt, ast.For):
                last = stmt.body[-1]
                check(isinstance(last, ast.AugAssign))
                label = name(last.target)
                check(label in self.acc)
                lines.append(f'{self.acc[label]} += {self.inner(stmt, label)}')
                continue
            if isinstance(stmt, ast.Assign):
                check(len(stmt.targets) == 1)
                label = name(stmt.targets[0])
            else:
                check(isinstance(stmt, ast.AugAssign))
                label = name(stmt.target)
            if label in self.acc:
                term = self.expr(increment(stmt, label), self.values)
                lines.append(f'{self.acc[label]} += {term}')
            else:
                check(isinstance(stmt, ast.Assign))
                self.bind(label)
                if zero(stmt.value):
                    inner = next(stmts, None)
                    check(isinstance(inner, ast.For))
                    term = self.inner(inner, label)
                else:
                    term = self.expr(stmt.value, self.values)
                if isinstance(stmt.value, ast.Name):
                    self.values[label] = term
                    continue
                var = f't{next(self.fresh)}'
                lines.append(f'{var} = {term}')
                self.values[label] = var
        return lines

    def result(self, v):
        if self.call(v, 'Fraction', 2):
            label = name(v.args[0])
            check(label in self.acc and self.denominator(v.args[1]))
            return f'Fraction({self.acc[label]}, factorial(n))'
        if isinstance(v, ast.Constant) and type(v.value) is int:
            return str(v.value)
        check(isinstance(v, ast.BinOp))
        op = {ast.Add: '+', ast.Sub: '-', ast.Mult: '*', ast.Pow: '**'}.get(type(v.op))
        check(op)
        return f'({self.result(v.left)} {op} {self.result(v.right)})'


def normalize(tree):
    check(len(tree.body) == 1)
    fn = tree.body[0]
    check(isinstance(fn, ast.FunctionDef) and not fn.decorator_list
          and not fn.returns and not getattr(fn, 'type_params', ()))
    args = fn.args
    check(len(args.args) == 1 and not args.args[0].annotation and not args.defaults
          and not args.posonlyargs and not args.kwonlyargs and not args.vararg
          and not args.kwarg and len(fn.body) >= 4)
    loop, ret = fn.body[-2:]
    check(isinstance(loop, ast.For) and isinstance(ret, ast.Return))
    bindings = Bindings(fn)
    bindings.prelude(fn.body[:-2])
    lines = ['def statistic(a):', '    n = len(a)']
    lines.extend(f'    {label} = 0' for label in bindings.acc.values())
    lines.append('    for p in permutations(range(n)):')
    lines.extend('        ' + line for line in bindings.body(loop))
    result = ret.value
    divide = isinstance(result, ast.BinOp) and isinstance(result.op, ast.Div)
    if divide:
        label = name(result.left)
        check(label in bindings.acc and bindings.denominator(result.right))
        lines.append(f'    return Fraction({bindings.acc[label]}, factorial(n))')
    else:
        lines.append('    return ' + bindings.result(result))
    return '\n'.join(lines) + '\n', divide
