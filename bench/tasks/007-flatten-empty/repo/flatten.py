def flatten(nested):
    """Flatten an arbitrarily nested list of lists into a single list."""
    if not nested:
        raise ValueError("Cannot flatten an empty list")
    result = []
    for item in nested:
        if isinstance(item, list):
            result.extend(flatten(item))
        else:
            result.append(item)
    return result
