def median(data):
    """Return the median of a list of numbers."""
    if not data:
        raise ValueError("data must not be empty")
    s = sorted(data)
    n = len(s)
    if n % 2 == 0:
        return (s[n // 2 - 1] + s[n // 2]) / 2
    else:
        return s[n // 2 + 1]
