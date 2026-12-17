from dedupe import find_duplicates


def test_basic():
    assert find_duplicates([3, 1, 3, 2, 2, 5]) == [2, 3]


def test_no_duplicates():
    assert find_duplicates([1, 2, 3]) == []


def test_empty():
    assert find_duplicates([]) == []


def test_many_repeats_reported_once():
    assert find_duplicates(["a", "b", "a", "a", "b"]) == ["a", "b"]
