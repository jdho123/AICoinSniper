from abc import abstractmethod
from msg_broker import broker
from service import Service
from message import Message
from typing import List
import asyncio

from logger import logger


class PairResolver(Service):
    def __init__(self):
        self._queue: asyncio.Queue[Message] = asyncio.Queue()
        self._resolver_task: asyncio.Task | None = None

    async def start(self):
        if self._resolver_task is None or self._resolver_task.done():
            self._resolver_task = asyncio.create_task(self._resolver_loop())

    async def stop(self):
        if self._resolver_task:
            self._resolver_task.cancel()
            try:
                await self._resolver_task
            except asyncio.CancelledError:
                pass
            self._resolver_task = None

    async def _resolver_loop(self):
        while True:
            try:
                msg = await self._queue.get()
                pair_address = await self._resolve(msg.signature, msg.logs)

                msg = self._create_message(pair_address)
                await broker.publish(msg)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in resolver loop: {e}")
                await asyncio.sleep(1)

    @abstractmethod
    async def _resolve(self, signture: str, logs: List[str]) -> str:
        pass

    @abstractmethod
    def _create_message(self, pair_address: str) -> Message:
        pass
