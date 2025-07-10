from message import (
    Message,
    PairResolvedMessage,
    RaydiumPairResolvedMessage,
    PumpSwapPairResolvedMessage,
    RaydiumPoolCreatedMessage,
    PumpSwapPoolCreatedMessage,
)
from abc import abstractmethod
from msg_broker import broker
from service import Service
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

        self._subscribe_handlers()

    async def stop(self):
        if self._resolver_task:
            self._resolver_task.cancel()
            try:
                await self._resolver_task
            except asyncio.CancelledError:
                pass
            self._resolver_task = None

    async def enqueue(self, msg: PairResolvedMessage):
        await self._queue.put(msg)

    async def _resolver_loop(self):
        while True:
            try:
                msg = await self._queue.get()
                _, pair_address = await self._resolve(msg.signature, msg.logs)

                if not pair_address:
                    logger.error(
                        f"Failed to resolve pair address for signature '{msg.signature}'"
                    )
                    continue

                logger.info(f"Resolved pair address '{pair_address}'")

                msg = self._create_message(pair_address)
                await broker.publish(msg)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in resolver loop: {e}")
                await asyncio.sleep(1)

    @abstractmethod
    def _subscribe_handlers(self):
        pass

    @abstractmethod
    async def _resolve(self, signture: str, logs: List[str]) -> str:
        pass

    @abstractmethod
    def _create_message(self, pair_address: str) -> Message:
        pass


class RaydiumPairResolver(PairResolver):
    from raydium.pool_utils import fetch_pair_address

    def _subscribe_handlers(self):
        broker.subscribe(RaydiumPoolCreatedMessage, self.enqueue)

    async def _resolve(self, signture: str, logs: List[str]) -> str:
        return await RaydiumPairResolver.fetch_pair_address(signture, logs)

    def _create_message(self, pair_address: str) -> Message:
        return RaydiumPairResolvedMessage(pair_address)


class PumpSwapPairResolver(PairResolver):
    from pump_swap.pool_utils import fetch_pair_address

    def _subscribe_handlers(self):
        broker.subscribe(PumpSwapPoolCreatedMessage, self.enqueue)

    async def _resolve(self, signture: str, logs: List[str]) -> str:
        return PumpSwapPairResolver.fetch_pair_address(signture, logs)

    def _create_message(self, pair_address: str) -> Message:
        return PumpSwapPairResolvedMessage(pair_address)
