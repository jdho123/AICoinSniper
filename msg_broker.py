from dataclasses import dataclass, Callable
from threading import Lock, Thread, Event
from collections import defaultdict
from queue import Queue
from typing import Any

from logger import logger


@dataclass
class Message:
    m_type: str
    payload: Any
