from word_counter import top_n_words


def test_most_frequent_included():
    text = "the cat sat on the mat the cat"
    result = top_n_words(text, 3)
    # 'the' (3x) and 'cat' (2x) are the two most common — both must appear
    assert "the" in result
    assert "cat" in result


def test_returns_a_list():
    result = top_n_words("hello world hello", 2)
    assert isinstance(result, list)
    assert len(result) >= 1
