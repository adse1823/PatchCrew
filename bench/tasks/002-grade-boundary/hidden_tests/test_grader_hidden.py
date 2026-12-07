import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from grader import get_grade


def test_exact_a_boundary():
    assert get_grade(90) == "A", "Score of 90 should be an A"


def test_exact_b_boundary():
    assert get_grade(80) == "B"


def test_exact_c_boundary():
    assert get_grade(70) == "C"


def test_exact_d_boundary():
    assert get_grade(60) == "D"


def test_just_below_a():
    assert get_grade(89) == "B"
