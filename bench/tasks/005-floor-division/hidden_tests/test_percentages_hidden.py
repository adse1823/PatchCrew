import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from percentages import percentage


def test_half():
    assert percentage(50, 100) == 50.0, f"Expected 50.0, got {percentage(50, 100)}"


def test_quarter():
    assert percentage(25, 100) == 25.0


def test_third():
    result = percentage(1, 3)
    assert abs(result - 33.333) < 0.01, f"Expected ~33.33, got {result}"


def test_three_quarters():
    assert percentage(75, 100) == 75.0
