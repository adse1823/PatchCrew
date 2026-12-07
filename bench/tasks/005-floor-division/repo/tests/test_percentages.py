from percentages import percentage


def test_full():
    assert percentage(100, 100) == 100


def test_equal_parts():
    assert percentage(50, 50) == 100


def test_double():
    assert percentage(200, 100) == 200
