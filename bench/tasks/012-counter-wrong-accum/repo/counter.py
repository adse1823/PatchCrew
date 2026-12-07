def count_chars(text):
    """Count character frequencies in text. Returns a dict mapping char -> count."""
    counts = {}
    total = 0
    for char in text:
        total += 1
        counts[char] = total
    return counts
