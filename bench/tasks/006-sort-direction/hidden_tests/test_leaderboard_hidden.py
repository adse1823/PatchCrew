import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from leaderboard import top_players


def test_top_one_is_highest():
    scores = {"Alice": 100, "Bob": 300, "Charlie": 200}
    result = top_players(scores, 1)
    assert result[0][0] == "Bob", f"Expected Bob (300), got {result[0]}"


def test_top_two_ordered_descending():
    scores = {"Alice": 100, "Bob": 300, "Charlie": 200, "Dave": 150}
    result = top_players(scores, 2)
    assert result[0][1] >= result[1][1], "First player should have higher score"
    assert result[0][0] == "Bob"


def test_scores_are_descending():
    scores = {f"p{i}": i * 10 for i in range(1, 6)}
    result = top_players(scores, 3)
    values = [s for _, s in result]
    assert values == sorted(values, reverse=True), f"Expected descending, got {values}"
