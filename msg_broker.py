from message import Message, MessageType
from collections import defaultdict
from typing import Callable, Type
from service import Service
import asyncio

from logger import logger


class MessageBroker(Service):
    def __init__(self):
        self._subscribers: defaultdict[MessageType, list[Callable[[Message], None]]] = (
            defaultdict(list)
        )

        self._queue: asyncio.Queue[Message] = asyncio.Queue()

        self._dispatch_task: asyncio.Task | None = None

    def subscribe(self, msg_cls: Type[Message], callback: Callable[[Message], None]):
        self._subscribers[msg_cls.m_type].append(callback)

    async def publish(self, message: Message):
        await self._queue.put(message)

    async def start(self):
        if self._dispatch_task is None or self._dispatch_task.done():
            self._dispatch_task = asyncio.create_task(self._dispatch_loop())

    async def stop(self):
        if self._dispatch_task:
            self._dispatch_task.cancel()
            try:
                await self._dispatch_task
            except asyncio.CancelledError:
                pass
            self._dispatch_task = None

    async def _dispatch_loop(self):
        try:
            while True:
                msg = await self._queue.get()
                handlers = self._subscribers.get(msg.m_type, [])

                for callback in handlers:
                    try:
                        result = callback(msg)
                        if asyncio.iscoroutine(result):
                            await result
                    except Exception as e:
                        logger.error(
                            f"Error in message handler '{callback.__name__}' for '{msg.m_type.name}': {e}"
                        )

                self._queue.task_done()
        except asyncio.CancelledError:
            pass


broker = MessageBroker()
