from leaderboard import top_players


def test_returns_n_players():
    scores = {"Alice": 100, "Bob": 200, "Charlie": 150}
    result = top_players(scores, 2)
    assert len(result) == 2


def test_all_players_when_n_equals_total():
    scores = {"Alice": 100, "Bob": 200}
    result = top_players(scores, 2)
    names = {r[0] for r in result}
    assert names == {"Alice", "Bob"}
