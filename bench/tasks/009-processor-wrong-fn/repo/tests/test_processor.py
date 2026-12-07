from processor import process


def test_no_duplicates():
    result = process([3, 1, 2, 1, 3])
    assert len(set(result)) == len(result)


def test_all_elements_present():
    result = process([3, 1, 2])
    assert set(result) == {1, 2, 3}


def test_empty():
    assert process([]) == []
