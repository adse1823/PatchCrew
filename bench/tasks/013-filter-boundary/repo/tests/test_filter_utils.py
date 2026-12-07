from filter_utils import filter_above


def test_clear_above():
    result = filter_above([1, 5, 10, 15], 7)
    assert result == [10, 15]


def test_nothing_above():
    assert filter_above([1, 2, 3], 10) == []


def test_all_above():
    result = filter_above([8, 9, 10], 5)
    assert result == [8, 9, 10]
