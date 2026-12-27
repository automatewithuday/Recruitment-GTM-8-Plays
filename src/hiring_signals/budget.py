"""Per-run spend cap. add() raises before the cap would be crossed."""
import threading


class BudgetExceeded(RuntimeError):
    pass


class Budget:
    def __init__(self, cap_usd: float):
        self.cap = cap_usd
        self.spent = 0.0
        self.incomplete: str | None = None  # "budget" or "error" once discovery skipped or stopped: the runner then caches no targets
        self._lock = threading.Lock()

    def mark(self, reason: str) -> None:
        """Record that this run's discovery is incomplete; "budget" outranks "error"."""
        if reason == "budget" or not self.incomplete:
            self.incomplete = reason

    def add(self, usd: float) -> None:
        with self._lock:
            if self.spent + usd > self.cap + 1e-9:
                raise BudgetExceeded(f"budget {self.cap:.2f} USD reached (spent {self.spent:.4f})")
            self.spent += usd
