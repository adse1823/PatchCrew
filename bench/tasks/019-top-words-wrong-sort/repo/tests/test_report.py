from report import top_n_words


def test_returns_tuples():
    result = top_n_words("hello world hello", 2)
    assert len(result) == 2
    assert all(isinstance(w, str) and isinstance(c, int) for w, c in result)


def test_limits_to_n():
    result = top_n_words("a b c d e f", 3)
    assert len(result) == 3


def test_single_word():
    result = top_n_words("hello hello hello", 1)
    assert result[0][0] == "hello"
    assert result[0][1] == 3
