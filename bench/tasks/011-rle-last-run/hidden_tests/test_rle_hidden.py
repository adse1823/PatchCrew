import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from rle import encode


def test_full_encoding():
    assert encode("aaabbc") == [(3, 'a'), (2, 'b'), (1, 'c')]


def test_single_char():
    assert encode("a") == [(1, 'a')], f"Got {encode('a')}"


def test_all_same():
    assert encode("aaa") == [(3, 'a')], f"Got {encode('aaa')}"


def test_round_trip_total_count():
    text = "aabbccdd"
    result = encode(text)
    total = sum(count for count, _ in result)
    assert total == len(text), f"Total chars {total} != {len(text)}"


def test_all_different():
    assert encode("abcd") == [(1, 'a'), (1, 'b'), (1, 'c'), (1, 'd')]
