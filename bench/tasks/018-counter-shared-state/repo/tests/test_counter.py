from counter import Counter


def test_initial_value():
    c = Counter(5)
    assert c.value == 5


def test_default_start():
    c = Counter()
    assert c.value == 0


def test_increment():
    c = Counter()
    c.increment(3)
    assert c.value == 3


def test_multiple_increments():
    c = Counter()
    c.increment(1)
    c.increment(4)
    assert c.value == 5
