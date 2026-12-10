from flatten import flatten


def test_one_level_nested():
    assert flatten([1, [2, 3], 4]) == [1, 2, 3, 4]


def test_nested_at_start():
    assert flatten([[1, 2], 3, 4]) == [1, 2, 3, 4]


def test_deeply_nested():
    assert flatten([[1, [2, 3]], [4, 5]]) == [1, 2, 3, 4, 5]


def test_all_nested():
    assert flatten([[1], [2], [3]]) == [1, 2, 3]
