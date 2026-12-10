from anagram import group_anagrams


def test_nonagrams_with_same_unique_letters_are_separated():
    # "aab" (2 a's, 1 b) and "abb" (1 a, 2 b's) are NOT anagrams
    result = group_anagrams(["aab", "abb"])
    assert len(result) == 2


def test_different_length_same_char_separated():
    # "aa" and "aaa" have different lengths — not anagrams
    result = group_anagrams(["aa", "aaa"])
    assert len(result) == 2


def test_duplicate_letter_anagrams_grouped_correctly():
    # "aab" and "baa" ARE anagrams and should be together; "abb" is not
    result = group_anagrams(["aab", "baa", "abb"])
    assert len(result) == 2
    flat = {tuple(sorted(g)) for g in result}
    assert tuple(sorted(["aab", "baa"])) in flat
