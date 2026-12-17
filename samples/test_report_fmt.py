from report_fmt import format_report


def test_two_rows():
    rows = [("apple", 3, 1.5), ("pear", 1, 2.0)]
    expected = "apple          3       4.50\npear           1       2.00\nTOTAL 6.50"
    assert format_report(rows) == expected


def test_empty():
    assert format_report([]) == "TOTAL 0.00"
