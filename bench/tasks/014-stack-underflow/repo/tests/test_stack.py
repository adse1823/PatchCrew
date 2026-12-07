from stack import Stack


def test_push_pop():
    s = Stack()
    s.push(1)
    s.push(2)
    assert s.pop() == 2
    assert s.pop() == 1


def test_peek_empty():
    s = Stack()
    assert s.peek() is None


def test_size_and_empty():
    s = Stack()
    assert s.is_empty()
    s.push(42)
    assert s.size() == 1
    assert not s.is_empty()
