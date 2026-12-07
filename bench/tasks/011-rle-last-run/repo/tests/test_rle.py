from rle import encode


def test_first_runs_present():
    result = encode("aaabbc")
    assert (3, 'a') in result
    assert (2, 'b') in result


def test_empty_string():
    assert encode("") == []


def test_multiple_runs_partial():
    result = encode("xxyyzz")
    assert len(result) >= 2
    assert result[0] == (2, 'x')
