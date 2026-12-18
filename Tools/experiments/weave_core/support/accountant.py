"""Average expense over every possible assignment of eight employees."""
from itertools import permutations
from math import factorial


def expected_cost(costs):
    employees = len(costs)
    expense = 0
    for assignment in permutations(range(employees)):
        expense += sum(costs[worker][assignment[worker]]
                       for worker in range(employees))
    return expense / factorial(employees)


if __name__ == '__main__':
    costs = [[100 + 3 * abs(worker - job) for job in range(8)]
             for worker in range(8)]
    print(f"Average assignment cost: ${expected_cost(costs):,.2f}")
