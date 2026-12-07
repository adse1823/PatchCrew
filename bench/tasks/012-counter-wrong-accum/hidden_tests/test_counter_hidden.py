import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from counter import count_chars


def test_interleaved_repeats():
    result = count_chars("abba")
    assert result == {'a': 2, 'b': 2}, f"Got {result}"


def test_hello():
    result = count_chars("hello")
    assert result['h'] == 1
    assert result['e'] == 1
    assert result['l'] == 2
    assert result['o'] == 1


def test_all_unique_exact():
    result = count_chars("abc")
    assert result == {'a': 1, 'b': 1, 'c': 1}, f"Got {result}"


def test_single_char():
    assert count_chars("z") == {'z': 1}
