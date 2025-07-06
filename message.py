from dataclasses import dataclass
from typing import List, ClassVar
from enum import Enum, auto


class MessageType(Enum):
    RAYDIUM_POOL_CREATED = auto()
    PUMP_SWAP_POOL_CREATED = auto()
    # Test-specific message type
    TEST_MESSAGE = auto()


@dataclass
class Message:
    m_type: ClassVar[MessageType]


# Log messages
@dataclass
class LogMessage(Message):
    signature: str
    logs: List[str]


@dataclass
class RaydiumPoolCreatedMessage(LogMessage):
    m_type: ClassVar[MessageType] = MessageType.RAYDIUM_POOL_CREATED


@dataclass
class PumpSwapPoolCreatedMessage(LogMessage):
    m_type: ClassVar[MessageType] = MessageType.PUMP_SWAP_POOL_CREATED
