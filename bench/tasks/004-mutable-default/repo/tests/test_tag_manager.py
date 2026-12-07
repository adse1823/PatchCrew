from tag_manager import add_tag


def test_add_to_explicit_list():
    custom = ["js"]
    result = add_tag("python", custom)
    assert "python" in result
    assert "js" in result
    assert len(result) == 2


def test_returns_list():
    result = add_tag("go", [])
    assert isinstance(result, list)
    assert "go" in result
