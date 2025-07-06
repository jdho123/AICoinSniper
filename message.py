from dataclasses import dataclass
from typing import List, ClassVar
from enum import Enum, auto


class MessageType(Enum):
    POOL_CREATED = auto()
    # Test-specific message type
    TEST_MESSAGE = auto()


@dataclass
class Message:
    m_type: ClassVar[MessageType]


@dataclass
class LogMessage(Message):
    signature: str
    logs: List[str]


@dataclass
class PoolCreatedMessage(LogMessage):
    m_type: ClassVar[MessageType] = MessageType.POOL_CREATED
