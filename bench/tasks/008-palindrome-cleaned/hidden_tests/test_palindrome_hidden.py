import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from palindrome import is_palindrome


def test_uppercase():
    assert is_palindrome("Racecar") is True
    assert is_palindrome("MADAM") is True


def test_with_spaces():
    assert is_palindrome("race car") is True
    assert is_palindrome("Never odd or even") is True


def test_mixed_case_spaces():
    assert is_palindrome("A man a plan a canal Panama") is True


def test_non_palindrome_uppercase():
    assert is_palindrome("Hello") is False
