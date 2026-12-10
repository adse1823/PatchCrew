from min_stack import MinStack


def test_basic_min():
    s = MinStack()
    s.push(3)
    s.push(1)
    s.push(5)
    assert s.get_min() == 1


def test_min_after_pop():
    s = MinStack()
    s.push(3)
    s.push(1)
    s.push(5)
    s.pop()
    assert s.get_min() == 1
    s.pop()
    assert s.get_min() == 3


def test_empty_min():
    s = MinStack()
    assert s.get_min() is None
