import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from stack import Stack


def test_pop_empty_returns_none():
    s = Stack()
    result = s.pop()
    assert result is None, f"Expected None, got {result!r}"


def test_pop_to_empty_then_pop_again():
    s = Stack()
    s.push(1)
    s.pop()
    result = s.pop()
    assert result is None, f"Expected None after draining stack, got {result!r}"


def test_pop_empty_does_not_raise():
    s = Stack()
    try:
        s.pop()
    except Exception as e:
        raise AssertionError(f"pop() on empty stack raised {type(e).__name__}: {e}")
