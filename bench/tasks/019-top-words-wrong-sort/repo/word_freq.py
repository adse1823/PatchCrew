def word_frequencies(text):
    """Return a dict mapping each word (lowercased) to its frequency."""
    words = text.lower().split()
    freq = {}
    for word in words:
        freq[word] = freq.get(word, 0) + 1
    return freq
