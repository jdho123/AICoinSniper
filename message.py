from dataclasses import dataclass
from enum import Enum, auto
from typing import Any


class MessageType(Enum):
    POOL_CREATED = auto()
    # Test-specific message type
    TEST_MESSAGE = auto()


@dataclass
class Message:
    m_type: MessageType
    payload: Any
