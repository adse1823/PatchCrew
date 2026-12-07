def count_chars(text):
    """Count character frequencies in text. Returns a dict mapping char -> count."""
    counts = {}
    for char in text:
        counts[char] = counts.get(char, 0) + 1
    return counts
