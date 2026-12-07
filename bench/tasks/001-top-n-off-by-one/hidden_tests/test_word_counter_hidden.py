import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from word_counter import top_n_words


def test_returns_exactly_n():
    text = " ".join(f"w{i} " * (10 - i) for i in range(10))
    for n in [1, 2, 3, 5]:
        result = top_n_words(text, n)
        assert len(result) == n, f"Expected {n} words, got {len(result)}: {result}"


def test_top_one_is_most_frequent():
    result = top_n_words("the the the cat dog", 1)
    assert len(result) == 1
    assert result[0] == "the"


def test_top_n_count_various():
    text = "the cat sat on the mat the"
    for n in [1, 2, 3]:
        result = top_n_words(text, n)
        assert len(result) == n, f"n={n}: expected {n} words, got {len(result)}"
