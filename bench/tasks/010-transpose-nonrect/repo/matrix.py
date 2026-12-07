def transpose(matrix):
    """Return the transpose of a 2D matrix."""
    rows = len(matrix)
    cols = len(matrix[0])
    result = [[0] * rows for _ in range(cols)]
    for i in range(rows):
        for j in range(cols):
            result[i][j] = matrix[j][i]
    return result
