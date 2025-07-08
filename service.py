from abc import ABC, abstractmethod


class Service(ABC):
    """
    Base class for all services.
    Work must be performed on a separate thread.
    """

    @abstractmethod
    def start(self):
        pass

    @abstractmethod
    def stop(self):
        pass
