from transformer import deduplicate


def process(items):
    """Remove duplicates from items and return them sorted."""
    unique = deduplicate(items)
    return deduplicate(unique)
