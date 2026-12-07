from matrix import transpose


def test_square_2x2():
    assert transpose([[1, 2], [3, 4]]) == [[1, 3], [2, 4]]


def test_square_3x3():
    matrix = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
    expected = [[1, 4, 7], [2, 5, 8], [3, 6, 9]]
    assert transpose(matrix) == expected
