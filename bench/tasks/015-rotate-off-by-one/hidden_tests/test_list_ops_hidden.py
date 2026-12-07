import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from list_ops import rotate_left


def test_rotate_by_one():
    assert rotate_left([1, 2, 3, 4], 1) == [2, 3, 4, 1]


def test_rotate_by_two():
    assert rotate_left([1, 2, 3, 4, 5], 2) == [3, 4, 5, 1, 2]


def test_rotate_full_cycle_exact():
    lst = [1, 2, 3]
    assert rotate_left(lst, 3) == [1, 2, 3]


def test_rotate_by_n_minus_1():
    assert rotate_left([1, 2, 3, 4], 3) == [4, 1, 2, 3]
