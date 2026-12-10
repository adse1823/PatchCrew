def flatten(nested):
    """Flatten an arbitrarily nested list into a single flat list."""
    result = []
    for item in nested:
        if isinstance(item, list):
            flatten(item)
        else:
            result.append(item)
    return result
