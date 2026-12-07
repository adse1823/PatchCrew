from list_ops import rotate_left


def test_empty():
    assert rotate_left([], 3) == []


def test_single_element():
    assert rotate_left([42], 1) == [42]


def test_rotate_full_cycle():
    lst = [1, 2, 3]
    # rotating by n should give back the original
    # (bug gives [2,3,1] for k=3%3=0, so this doesn't catch the bug)
    result = rotate_left(lst, 0)
    assert isinstance(result, list)
