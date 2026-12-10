class Counter:
    """A counter that tracks the running value after each increment."""
    history = []

    def __init__(self, start=0):
        self.value = start

    def increment(self, amount=1):
        self.value += amount
        self.history.append(self.value)

    def get_history(self):
        return list(self.history)
