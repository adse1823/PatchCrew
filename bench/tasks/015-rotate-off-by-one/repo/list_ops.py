def rotate_left(lst, k):
    """Rotate list left by k positions. rotate_left([1,2,3,4,5], 2) -> [3,4,5,1,2]"""
    if not lst:
        return lst
    n = len(lst)
    k = k % n
    return lst[k + 1:] + lst[:k + 1]
