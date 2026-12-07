import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from filter_utils import filter_above


def test_includes_threshold():
    result = filter_above([1, 5, 10, 15], 10)
    assert 10 in result, "threshold value 10 should be included"
    assert 15 in result


def test_exact_threshold():
    result = filter_above([7, 8, 9], 7)
    assert result == [7, 8, 9], f"Expected [7,8,9], got {result}"


def test_all_equal_to_threshold():
    result = filter_above([5, 5, 5], 5)
    assert result == [5, 5, 5]
