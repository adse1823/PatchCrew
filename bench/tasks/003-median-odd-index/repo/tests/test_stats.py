from stats import median


def test_even_length_pair():
    assert median([1, 2]) == 1.5


def test_even_length_four():
    assert median([1, 2, 3, 4]) == 2.5


def test_even_length_unordered():
    assert median([4, 1, 3, 2]) == 2.5
