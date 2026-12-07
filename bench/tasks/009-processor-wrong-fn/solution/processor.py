from transformer import deduplicate, sort_items


def process(items):
    """Remove duplicates from items and return them sorted."""
    unique = deduplicate(items)
    return sort_items(unique)
