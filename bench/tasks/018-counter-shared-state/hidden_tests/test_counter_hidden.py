from counter import Counter


def test_new_counter_has_empty_history():
    c1 = Counter()
    c1.increment(1)
    c1.increment(2)
    c2 = Counter()
    assert c2.get_history() == []


def test_separate_counters_have_separate_histories():
    c1 = Counter()
    c2 = Counter()
    c1.increment(10)
    c2.increment(20)
    assert c1.get_history() == [10]
    assert c2.get_history() == [20]


def test_history_tracks_running_value():
    c = Counter()
    c.increment(1)
    c.increment(2)
    c.increment(3)
    assert c.get_history() == [1, 3, 6]
