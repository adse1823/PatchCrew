import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from stats import median


def test_single_element():
    assert median([42]) == 42, "median([42]) should be 42"


def test_three_elements():
    assert median([1, 2, 3]) == 2


def test_five_elements():
    assert median([1, 2, 3, 4, 5]) == 3


def test_odd_unsorted():
    assert median([5, 1, 3]) == 3


def test_odd_duplicates():
    assert median([2, 2, 2]) == 2
