"""Show the cost of rounding before subtracting two large moments."""


def variance(xs, w):
    return [(w*sum(x*x for x in xs[i-w:i]) - sum(xs[i-w:i])**2)/(w*w)
            for i in range(w, len(xs)+1)]


def covariance(xs, ys, w):
    return [(w*sum(x*y for x, y in zip(xs[i-w:i], ys[i-w:i]))
             - sum(xs[i-w:i])*sum(ys[i-w:i]))/(w*w)
            for i in range(w, len(xs)+1)]


def raw_variance(xs, w):
    return [sum(x**2 for x in xs[i-w:i])/w - (sum(xs[i-w:i])/w)**2
            for i in range(w, len(xs)+1)]


if __name__ == '__main__':
    values = [10**12, 10**12+1]*1024
    print('Variance with integer numerator', variance(values, 256)[0])
    print('Variance with two rounded means', raw_variance(values, 256)[0])
    print('Covariance with reversed signal', covariance(values, values[::-1], 256)[0])
