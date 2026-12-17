def format_report(rows):
    """rows is a list of (name, quantity, unit_price). Returns a text report."""
    out = ""
    total = 0.0
    for r in rows:
        line = "%-10s %5d %10.2f" % (r[0], r[1], r[2] * r[1])
        out = out + line + "\n"
        total = total + r[2] * r[1]
    out = out + "TOTAL %.2f" % total
    return out


def benchmark():
    rows = [("item%d" % (i % 50), i % 7 + 1, 1.5 + i % 13) for i in range(20000)]
    return format_report(rows)
