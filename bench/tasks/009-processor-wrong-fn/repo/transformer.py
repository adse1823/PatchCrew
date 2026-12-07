def deduplicate(items):
    """Remove duplicate items, preserving insertion order."""
    seen = set()
    result = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def sort_items(items):
    """Sort items in ascending order."""
    return sorted(items)
