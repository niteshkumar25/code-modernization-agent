def find_duplicates(items):
    """Return a sorted list of the values that appear more than once."""
    result = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if items[i] == items[j] and items[i] not in result:
                result.append(items[i])
    result.sort()
    return result


def benchmark():
    data = [i % 1000 for i in range(2000)]
    return find_duplicates(data)
