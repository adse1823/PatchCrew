from flatten import flatten


def test_simple_nested():
    assert flatten([[1, 2], [3, 4]]) == [1, 2, 3, 4]


def test_deeply_nested():
    assert flatten([[1, [2, 3]], [4]]) == [1, 2, 3, 4]


def test_already_flat():
    assert flatten([[1], [2], [3]]) == [1, 2, 3]
