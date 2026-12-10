from csv_parser import parse_csv_line


def test_simple_unquoted():
    assert parse_csv_line("a,b,c") == ["a", "b", "c"]


def test_single_field():
    assert parse_csv_line("hello") == ["hello"]


def test_empty_field():
    assert parse_csv_line("a,,c") == ["a", "", "c"]
