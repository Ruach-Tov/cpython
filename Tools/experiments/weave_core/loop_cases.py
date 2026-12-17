"""Frozen Python loops. State values use integer ticks unless noted."""
from fractions import Fraction


def mortgage(balance, payment, rate, count):
    history = []
    for _ in range(count):
        interest = balance * rate
        balance = round(balance - (payment - interest))
        history.append(balance)
    return history


def savings(balance, deposit, rate, count):
    history = []
    for _ in range(count):
        balance = round(balance + balance * rate + deposit)
        history.append(balance)
    return history


def moving_average(value, samples, weight):
    history = []
    for sample in samples:
        value = round(value + weight * (sample - value))
        history.append(value)
    return history


def population(size, growth, count):
    history = []
    for _ in range(count):
        size = round(size * (1 + growth))
        history.append(size)
    return history


def cooling(temperature, ambient, decay, count):
    history = []
    for _ in range(count):
        difference = temperature - ambient
        temperature = round(ambient + difference * decay)
        history.append(temperature)
    return history


def portfolio(loans, count):
    totals = [0] * count
    for balance, rate, payment in loans:
        for i in range(count):
            balance = round(balance * (1 + rate) - payment)
            totals[i] += balance
    return totals


def fibonacci(count):
    a, b = 0, 1
    history = []
    for _ in range(count):
        a, b = b, a + b
        history.append(a)
    return history


def pid(errors, kp, ki, kd):
    history = []
    area = last = 0
    for error in errors:
        area += error
        change = error - last
        last = error
        history.append(kp * error + ki * area + kd * change)
    return history


def recurrent_net(samples, weights):
    # Two hidden units, simultaneous update, fixed-point ReLU.
    u, v = 0, 0
    history = []
    for sample in samples:
        x = weights[0][0] * u + weights[0][1] * v + sample
        y = weights[1][0] * u + weights[1][1] * v - sample
        u, v = max(0, x // 8), max(0, y // 8)
        history.append((u, v))
    return history


def bubble_sort(items):
    a = list(items)
    for end in range(len(a)-1, 0, -1):
        for i in range(end):
            if a[i] > a[i+1]:
                a[i], a[i+1] = a[i+1], a[i]
    return a


def cases():
    f = Fraction
    signal = tuple((73*i % 401) - 200 for i in range(512))
    loans = tuple((25000000 + 17000*i, f(30+i, 10000), 130000 + i*250)
                  for i in range(16))
    yield 'development', mortgage, (25000000, 126671, f(3, 800), 360)
    yield 'development', savings, (10000, 550, f(1, 400), 240)
    yield 'development', moving_average, (10, signal, f(1, 8))
    yield 'holdout', population, (12457, f(17, 1000), 200)
    yield 'holdout', cooling, (95000, -5250, f(127, 128), 512)
    yield 'holdout', portfolio, (loans, 360)
    yield 'holdout', fibonacci, (500,)
    yield 'holdout', pid, (signal, 8, 2, 3)
    yield 'holdout', recurrent_net, (signal, ((5, 2), (-1, 6)))
    yield 'control', bubble_sort, (signal[:100] + signal[:12],)
