"""Run with -X weave=explain to see the power-sum derivation."""


def total_squared_distance(xs):
    return sum((x - y)**2 for x in xs for y in xs)


if __name__ == '__main__':
    print(total_squared_distance(list(range(1024))))
