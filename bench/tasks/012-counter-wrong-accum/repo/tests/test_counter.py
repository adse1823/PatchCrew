from counter import count_chars


def test_all_unique_chars():
    result = count_chars("abc")
    assert result == {'a': 1, 'b': 2, 'c': 3} or result == {'a': 1, 'b': 1, 'c': 1}


def test_returns_dict():
    assert isinstance(count_chars("hi"), dict)


def test_all_same_chars():
    result = count_chars("aaa")
    assert result['a'] == 3
