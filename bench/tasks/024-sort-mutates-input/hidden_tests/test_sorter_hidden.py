from sorter import sort_students


def test_input_not_mutated():
    students = [
        {'name': 'Alice', 'gpa': 3.2},
        {'name': 'Bob', 'gpa': 3.8},
        {'name': 'Carol', 'gpa': 3.5},
    ]
    original_order = [s['name'] for s in students]
    sort_students(students)
    assert [s['name'] for s in students] == original_order


def test_returns_new_list():
    students = [{'name': 'Alice', 'gpa': 3.2}]
    result = sort_students(students)
    assert result is not students


def test_sorted_result_independent_of_original():
    students = [
        {'name': 'X', 'gpa': 2.0},
        {'name': 'Y', 'gpa': 4.0},
    ]
    result = sort_students(students)
    assert result[0]['name'] == 'Y'
    assert students[0]['name'] == 'X'
