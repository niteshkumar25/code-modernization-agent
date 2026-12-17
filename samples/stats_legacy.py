def mean(values):
    total = 0
    for v in values:
        total += v
    return total / len(values)


def median(values):
    data = list(values)
    n = len(data)
    for i in range(n):  # bubble sort
        for j in range(0, n - i - 1):
            if data[j] > data[j + 1]:
                data[j], data[j + 1] = data[j + 1], data[j]
    mid = n // 2
    if n % 2 == 1:
        return data[mid]
    return (data[mid - 1] + data[mid]) / 2


def stdev(values):
    m = mean(values)
    acc = 0
    for v in values:
        acc += (v - m) ** 2
    return (acc / len(values)) ** 0.5


def benchmark():
    import random

    rnd = random.Random(1)
    data = [rnd.random() for _ in range(2000)]
    return mean(data), median(data), stdev(data)
