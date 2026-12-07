def is_palindrome(s):
    """Return True if s is a palindrome (ignoring case and spaces)."""
    cleaned = s.lower().replace(" ", "")
    return cleaned == cleaned[::-1]
