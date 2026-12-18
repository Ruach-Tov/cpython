"""Estimate a warm execution crossover from source shape, once at translation."""
import ast
from . import walk
from math import factorial, perm


class Cost:
    __slots__ = ('reads', 'generators', 'width', 'updates')

    def __init__(self, reads, generators, width, updates):
        self.reads = reads
        self.generators = generators
        self.width = width
        self.updates = updates

    def __repr__(self):
        return (f'Cost(reads={self.reads}, generators={self.generators}, '
                f'width={self.width}, updates={self.updates})')

    def estimates(self, n):
        """Rough nanosecond weights for small inputs on the development host."""
        direct = factorial(n) * (60 + 20*self.reads + self.generators*(200 + 40*n))
        unit = 500 if self.generators else 700
        local = (16000*self.updates + 4000*n*self.generators
                 + unit*self.reads*perm(n, self.width))
        return direct, local

    def crossover(self):
        # Cap speculation about factorial work. Never compute a large factorial.
        for n in range(max(2, self.width), 8):
            direct, local = self.estimates(n)
            if direct * 4 >= local * 5:
                return n
        return 8


def analyze(loop):
    reads = generators = updates = width = 0
    for stmt in loop.body:
        updates += isinstance(stmt, ast.AugAssign)
        # A generator body is repeated over its range. Estimate its local
        # support separately from other sums in the same product.
        for node in walk(stmt.value):
            if isinstance(node, ast.GeneratorExp):
                generators += 1
            if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Subscript):
                reads += 1
        expr = stmt.value.args[0] if isinstance(stmt, ast.AugAssign) else stmt.value
        width = max(width, term_width(expr))
    return Cost(max(1, reads), generators, min(3, width), updates)


def term_width(expr):
    # Addition commutes with expectation. Never split a sum under a
    # nonlinear operator. Generator sums have their own local support.
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add):
        return max(term_width(expr.left), term_width(expr.right))
    stack = [expr]
    width = 0
    outer = set()
    while stack:
        node = stack.pop()
        if isinstance(node, ast.GeneratorExp):
            width = max(width, term_width(node.elt))
            continue
        if (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name)
                and node.value.id == 'p'):
            outer.add(expression_key(node.slice))
        stack.extend(ast.iter_child_nodes(node))
    return max(width, len(outer))

def expression_key(node):
    """Compare normalized subscript expressions without rendering the AST."""
    if isinstance(node, ast.AST):
        return (type(node), tuple(expression_key(x) for _, x in ast.iter_fields(node)))
    if isinstance(node, list):
        return tuple(map(expression_key, node))
    return node
