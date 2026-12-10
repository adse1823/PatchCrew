def sort_students(students):
    students.sort(key=lambda s: s['gpa'], reverse=True)
    return students
