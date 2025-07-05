from enum import Enum, auto


class MessageType(Enum):
    POOL_CREATED = auto()
    # Test-specific message type
    TEST_MESSAGE = auto()
