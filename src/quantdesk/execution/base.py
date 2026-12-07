from abc import ABC, abstractmethod
from ..models import Fill, OrderRequest

class ExecutionAdapter(ABC):
    @abstractmethod
    async def submit(self, order: OrderRequest) -> Fill:
        raise NotImplementedError
