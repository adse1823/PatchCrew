from binary_search import binary_search


def test_found_last_element():
    assert binary_search([1, 3, 5, 7, 9], 9) == 4


def test_single_element_found():
    assert binary_search([42], 42) == 0


def test_two_elements_second():
    assert binary_search([3, 7], 7) == 1


def test_found_at_every_position():
    arr = [10, 20, 30, 40, 50]
    for i, val in enumerate(arr):
        assert binary_search(arr, val) == i
