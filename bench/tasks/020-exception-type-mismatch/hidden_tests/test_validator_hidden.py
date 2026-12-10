import pytest
from validator import process_student


def test_negative_age_raises_value_error():
    with pytest.raises(ValueError):
        process_student(-1, 50)


def test_age_too_high_raises_value_error():
    with pytest.raises(ValueError):
        process_student(200, 50)


def test_score_out_of_range_raises_value_error():
    with pytest.raises(ValueError):
        process_student(20, 101)


def test_value_error_not_type_error_for_range():
    # Specifically check it's NOT TypeError (the bug)
    try:
        process_student(-1, 50)
        assert False, "should have raised"
    except TypeError:
        assert False, "raised TypeError — should be ValueError"
    except ValueError:
        pass
