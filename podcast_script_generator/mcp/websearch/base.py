from abc import ABC, abstractmethod


class BaseSearchProvider(ABC):
    @abstractmethod
    def search(self, query: str, num_results: int, **kwargs):
        """Perform a search with the given query and return the specified number of results."""
        pass
