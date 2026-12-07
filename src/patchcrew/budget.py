import time
from dataclasses import dataclass, field


class BudgetExceeded(Exception):
    pass


@dataclass
class Budget:
    max_steps: int = 20
    max_cost_usd: float = 1.00
    max_seconds: float = 180.0

    _steps: int = field(default=0, repr=False, init=False)
    _cost_usd: float = field(default=0.0, repr=False, init=False)
    _start: float = field(default_factory=time.perf_counter, repr=False, init=False)

    def record_step(self) -> None:
        self._steps += 1

    def record_cost(self, cost: float) -> None:
        self._cost_usd += cost

    def check(self) -> None:
        if self._steps >= self.max_steps:
            raise BudgetExceeded(f"step limit {self.max_steps} reached")
        elapsed = time.perf_counter() - self._start
        if elapsed >= self.max_seconds:
            raise BudgetExceeded(f"time limit {self.max_seconds}s reached ({elapsed:.1f}s elapsed)")
        if self._cost_usd >= self.max_cost_usd:
            raise BudgetExceeded(f"cost limit ${self.max_cost_usd:.2f} reached (${self._cost_usd:.4f} spent)")

    @property
    def steps(self) -> int:
        return self._steps

    @property
    def cost_usd(self) -> float:
        return self._cost_usd

    @property
    def elapsed_seconds(self) -> float:
        return time.perf_counter() - self._start
