from threading import Lock, Thread, Event
from collections import defaultdict
from msg_types import MessageType
from dataclasses import dataclass
from typing import Any, Callable
from queue import Queue, Empty

from logger import logger


@dataclass
class Message:
    m_type: MessageType
    payload: Any


class MessageBroker:
    def __init__(self):
        self._subscribers = defaultdict(list)

        self._dispatch_thread = Thread(target=self._dispatch_loop, daemon=True)
        self._stop_evt = Event()
        self._queue = Queue()

        self._lock = Lock()

        self._dispatch_thread.start()

    def subscribe(self, m_type: MessageType, callback: Callable[[Message], None]):
        with self._lock:
            self._subscribers[m_type].append(callback)

    def publish(self, message: Message):
        self._queue.put(message)

    def stop(self):
        self._stop_evt.set()
        self._dispatch_thread.join()

    def _dispatch_loop(self):
        while not self._stop_evt.is_set():
            try:
                msg = self._queue.get(timeout=0.1)
            except Empty:
                continue
            handlers = self._subscribers.get(msg.m_type, [])

            for callback in handlers:
                try:
                    callback(msg)
                except Exception as e:
                    logger.error(
                        f"Error in message handler '{callback.__name__}' for '{msg.m_type.name}': {e}"
                    )

            self._queue.task_done()


broker = MessageBroker()
