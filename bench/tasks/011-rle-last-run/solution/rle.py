def encode(s):
    """Run-length encode a string. 'aaabbc' -> [(3, 'a'), (2, 'b'), (1, 'c')]"""
    if not s:
        return []
    runs = []
    current = s[0]
    count = 1
    for char in s[1:]:
        if char == current:
            count += 1
        else:
            runs.append((count, current))
            current = char
            count = 1
    runs.append((count, current))
    return runs
