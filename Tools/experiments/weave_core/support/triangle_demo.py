"""Compare two strict triangles with -X weave=explain."""


def squared(xs):
    return sum((xs[i] - xs[j])**2 for i in range(len(xs)) for j in range(i))


def cubed(xs):
    return sum((xs[i] - xs[j])**3 for i in range(len(xs)) for j in range(i))


if __name__ == '__main__':
    values = list(range(256))
    for gap in (squared, cubed):
        print(gap.__name__, gap(values), gap(values[::-1]))
