def group_anagrams(words):
    groups = {}
    for word in words:
        key = ''.join(sorted(set(word)))
        if key not in groups:
            groups[key] = []
        groups[key].append(word)
    return list(groups.values())
