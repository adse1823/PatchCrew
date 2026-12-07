import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from matrix import transpose


def test_rectangle_3x2():
    matrix = [[1, 2], [3, 4], [5, 6]]
    expected = [[1, 3, 5], [2, 4, 6]]
    assert transpose(matrix) == expected


def test_rectangle_2x3():
    matrix = [[1, 2, 3], [4, 5, 6]]
    expected = [[1, 4], [2, 5], [3, 6]]
    assert transpose(matrix) == expected


def test_single_row():
    assert transpose([[1, 2, 3]]) == [[1], [2], [3]]


def test_single_column():
    assert transpose([[1], [2], [3]]) == [[1, 2, 3]]
