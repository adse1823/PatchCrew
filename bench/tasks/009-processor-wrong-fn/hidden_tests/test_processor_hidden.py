import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from processor import process


def test_sorted_output():
    assert process([3, 1, 2, 1, 3]) == [1, 2, 3]


def test_sorted_unique():
    assert process([5, 2, 8, 2, 5, 1]) == [1, 2, 5, 8]


def test_already_sorted():
    assert process([1, 2, 3]) == [1, 2, 3]


def test_reverse_input():
    assert process([5, 4, 3, 2, 1]) == [1, 2, 3, 4, 5]
