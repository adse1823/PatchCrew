def add_tag(item, tags=None):
    """Add item to a tag list and return the updated list."""
    if tags is None:
        tags = []
    tags.append(item)
    return tags
