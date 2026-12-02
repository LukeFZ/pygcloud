from dataclasses import dataclass


@dataclass(slots=True)
class Counter:
    _current: int

    def __init__(self, initial: int = 0):
        self._current = initial

    def get_next(self) -> int:
        value = self._current
        self._current += 1
        return value

    def get_current(self) -> int:
        return self._current
