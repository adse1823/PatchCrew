import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from flatten import flatten


def test_empty_outer():
    assert flatten([]) == []


def test_empty_inner():
    assert flatten([[1, 2], [], [3]]) == [1, 2, 3]


def test_all_empty_sublists():
    assert flatten([[], [], []]) == []


def test_nested_empty():
    assert flatten([[[], [1]], []]) == [1]
