def top_players(scores, n):
    """Return the top n (name, score) tuples, highest score first."""
    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return list(ranked[:n])
