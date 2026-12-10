from binary_search import binary_search


def test_found_in_middle():
    assert binary_search([1, 3, 5, 7, 9], 5) == 2


def test_not_found():
    assert binary_search([1, 3, 5, 7, 9], 4) == -1


def test_empty():
    assert binary_search([], 1) == -1


def test_found_near_start():
    assert binary_search([1, 3, 5, 7, 9], 1) == 0
