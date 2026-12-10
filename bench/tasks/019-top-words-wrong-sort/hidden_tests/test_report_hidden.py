from report import top_n_words


def test_most_frequent_comes_first():
    result = top_n_words("the cat sat on the mat the", 3)
    assert result[0] == ("the", 3)


def test_alphabetically_last_word_wins_by_frequency():
    # 'zebra' would come last alphabetically but appears most often
    result = top_n_words("zebra zebra zebra apple banana", 1)
    assert result[0][0] == "zebra"
    assert result[0][1] == 3


def test_order_is_descending_by_count():
    result = top_n_words("a a a b b c", 3)
    counts = [c for _, c in result]
    assert counts == sorted(counts, reverse=True)
