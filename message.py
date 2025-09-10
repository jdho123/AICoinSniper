from raydium.pool_utils import AmmV4PoolKeys
from pump_swap.pool_utils import PoolKeys
from dataclasses import dataclass
from typing import List, ClassVar
from enum import Enum, auto


class MessageType(Enum):
    RAYDIUM_POOL_CREATED = auto()
    PUMP_SWAP_POOL_CREATED = auto()
    RAYDIUM_PAIR_RESOLVED = auto()
    PUMP_SWAP_PAIR_RESOLVED = auto()
    # Test-specific message type
    TEST_MESSAGE = auto()


@dataclass
class Message:
    m_type: ClassVar[MessageType]


# Dummy message for testing
@dataclass
class TestMessage(Message):
    m_type: ClassVar[MessageType] = MessageType.TEST_MESSAGE


# Pool creation messages
@dataclass
class PoolCreatedMessage(Message):
    signature: str
    logs: List[str]


@dataclass
class RaydiumPoolCreatedMessage(PoolCreatedMessage):
    m_type: ClassVar[MessageType] = MessageType.RAYDIUM_POOL_CREATED


@dataclass
class PumpSwapPoolCreatedMessage(PoolCreatedMessage):
    m_type: ClassVar[MessageType] = MessageType.PUMP_SWAP_POOL_CREATED


# Pair resolved messages
@dataclass
class PairResolvedMessage(Message):
    pair_address: str
    pool_keys: AmmV4PoolKeys | PoolKeys


@dataclass
class RaydiumPairResolvedMessage(PairResolvedMessage):
    m_type: ClassVar[MessageType] = MessageType.RAYDIUM_PAIR_RESOLVED


@dataclass
class PumpSwapPairResolvedMessage(PairResolvedMessage):
    m_type: ClassVar[MessageType] = MessageType.PUMP_SWAP_PAIR_RESOLVED
