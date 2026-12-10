from calculator import calculate_tax


def test_ten_percent_of_hundred():
    assert calculate_tax(100, 10) == "$10.00"


def test_twenty_percent():
    assert calculate_tax(50, 20) == "$10.00"
