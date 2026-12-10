from anagram import group_anagrams


def test_classic_example():
    result = group_anagrams(["eat", "tea", "tan", "ate", "nat", "bat"])
    assert len(result) == 3


def test_single_word():
    result = group_anagrams(["hello"])
    assert len(result) == 1


def test_empty():
    result = group_anagrams([])
    assert result == []
