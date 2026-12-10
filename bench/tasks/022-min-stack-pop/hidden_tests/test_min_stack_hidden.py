from min_stack import MinStack


def test_push_duplicate_min_then_pop():
    s = MinStack()
    s.push(2)
    s.push(2)
    s.pop()
    assert s.get_min() == 2


def test_min_survives_duplicate_minimum_pop():
    s = MinStack()
    s.push(5)
    s.push(1)
    s.push(1)
    s.pop()
    assert s.get_min() == 1


def test_larger_then_duplicate_min():
    s = MinStack()
    s.push(3)
    s.push(1)
    s.push(1)
    s.pop()
    assert s.get_min() == 1
    s.pop()
    assert s.get_min() == 3
