from grader import get_grade


def test_typical_scores():
    assert get_grade(95) == "A"
    assert get_grade(85) == "B"
    assert get_grade(75) == "C"
    assert get_grade(65) == "D"
    assert get_grade(55) == "F"


def test_zero_and_hundred():
    assert get_grade(0) == "F"
    assert get_grade(100) == "A"
