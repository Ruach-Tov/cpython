"""Private, experimental Weave permutation support."""


def walk(node):
    """Traverse the tree without requiring collections for a deque."""
    from ast import iter_child_nodes
    stack = [node]
    while stack:
        current = stack.pop()
        yield current
        stack.extend(iter_child_nodes(current))
