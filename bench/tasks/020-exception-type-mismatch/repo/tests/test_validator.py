import pytest
from validator import process_student


def test_valid_student():
    assert process_student(20, 85.0) == (20, 85.0)


def test_wrong_age_type_raises_type_error():
    with pytest.raises(TypeError):
        process_student("twenty", 85)


def test_wrong_score_type_raises_type_error():
    with pytest.raises(TypeError):
        process_student(20, "ninety")


def test_valid_edge_cases():
    assert process_student(0, 0) == (0, 0.0)
    assert process_student(150, 100) == (150, 100.0)
