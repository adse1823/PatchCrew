from calculator import calculate_tax


def test_fractional_tax():
    assert calculate_tax(10.00, 15) == "$1.50"


def test_small_rate():
    assert calculate_tax(7.99, 8) == "$0.64"


def test_less_than_fifty_cents():
    assert calculate_tax(5.00, 15) == "$0.75"
