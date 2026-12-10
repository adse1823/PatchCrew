from csv_parser import parse_csv_line


def test_quoted_field_has_no_quote_chars():
    result = parse_csv_line('"hello",world')
    assert result[0] == "hello"


def test_quoted_field_containing_comma():
    result = parse_csv_line('"foo,bar",baz')
    assert result == ["foo,bar", "baz"]


def test_all_quoted_fields():
    result = parse_csv_line('"a","b","c"')
    assert result == ["a", "b", "c"]
