from word_freq import word_frequencies


def top_n_words(text, n=5):
    """Return the n most frequent words as (word, count) pairs, most frequent first."""
    freq = word_frequencies(text)
    ranked = sorted(freq.items(), key=lambda x: x[1], reverse=True)
    return ranked[:n]
