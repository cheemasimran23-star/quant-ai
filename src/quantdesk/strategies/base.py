from abc import ABC, abstractmethod
from ..models import Signal

class Strategy(ABC):
    name: str
    @abstractmethod
    def evaluate(self, market_snapshot: dict) -> Signal | None:
        raise NotImplementedError
