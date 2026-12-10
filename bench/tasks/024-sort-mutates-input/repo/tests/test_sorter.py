from sorter import sort_students


def test_sorts_by_gpa_descending():
    students = [
        {'name': 'Alice', 'gpa': 3.2},
        {'name': 'Bob', 'gpa': 3.8},
        {'name': 'Carol', 'gpa': 3.5},
    ]
    result = sort_students(students)
    assert result[0]['name'] == 'Bob'
    assert result[1]['name'] == 'Carol'
    assert result[2]['name'] == 'Alice'


def test_single_student():
    students = [{'name': 'Dave', 'gpa': 3.0}]
    result = sort_students(students)
    assert result == [{'name': 'Dave', 'gpa': 3.0}]
