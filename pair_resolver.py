from raydium.pool_utils import (
    fetch_pair_address as ray_fetch_pair_address,
    fetch_amm_v4_pool_keys as ray_fetch_pool_keys,
)
from pump_swap.pool_utils import (
    fetch_pair_address as pump_fetch_pair_address,
    fetch_pool_keys as pump_fetch_pool_keys,
)
from message import (
    PoolCreatedMessage,
    PairResolvedMessage,
    RaydiumPairResolvedMessage,
    PumpSwapPairResolvedMessage,
    RaydiumPoolCreatedMessage,
    PumpSwapPoolCreatedMessage,
)
from raydium.pool_utils import AmmV4PoolKeys
from pump_swap.pool_utils import PoolKeys
from abc import abstractmethod
from msg_broker import broker
from service import Service
from typing import List
import asyncio

from logger import logger


class PairResolver(Service):
    def __init__(self):
        self._queue: asyncio.Queue[PairResolvedMessage] = asyncio.Queue()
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

    async def enqueue(self, msg: PoolCreatedMessage):
        await self._queue.put(msg)

    async def _resolver_loop(self):
        while True:
            try:
                msg = await self._queue.get()
                pair_address = await self._resolve_pair_address(msg.signature, msg.logs)

                if not pair_address:
                    logger.error(
                        f"Failed to resolve pair address for signature '{msg.signature}'"
                    )
                    continue

                logger.info(f"Resolved pair address '{pair_address}'")

                pool_keys = await self._resolve_pool_keys(pair_address)

                if not pool_keys:
                    logger.error(
                        f"Failed to resolve pool keys for pair address '{pair_address}'"
                    )
                    continue

                logger.info(f"Resolved pool keys for pair address '{pair_address}'")

                msg = self._create_message(pair_address, pool_keys)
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
    async def _resolve_pair_address(
        self, signature: str, logs: List[str]
    ) -> str | None:
        pass

    @abstractmethod
    async def _resolve_pool_keys(
        self, pair_address: str
    ) -> AmmV4PoolKeys | PoolKeys | None:
        pass

    @abstractmethod
    def _create_message(
        self, pair_address: str, pool_keys: AmmV4PoolKeys | PoolKeys
    ) -> PairResolvedMessage:
        pass


class RaydiumPairResolver(PairResolver):
    def _subscribe_handlers(self):
        broker.subscribe(RaydiumPoolCreatedMessage, self.enqueue)

    async def _resolve_pair_address(
        self, signature: str, logs: List[str]
    ) -> str | None:
        success, pair_address = await ray_fetch_pair_address(signature, logs)
        if not success:
            return None

        return pair_address

    async def _resolve_pool_keys(self, pair_address: str) -> AmmV4PoolKeys | None:
        return await ray_fetch_pool_keys(pair_address)

    def _create_message(
        self, pair_address: str, pool_keys: AmmV4PoolKeys
    ) -> PairResolvedMessage:
        return RaydiumPairResolvedMessage(pair_address, pool_keys)


class PumpSwapPairResolver(PairResolver):
    def _subscribe_handlers(self):
        broker.subscribe(PumpSwapPoolCreatedMessage, self.enqueue)

    async def _resolve_pair_address(
        self, signature: str, logs: List[str]
    ) -> str | None:
        success, pair_address = pump_fetch_pair_address(signature, logs)
        if not success:
            return None

        return pair_address

    async def _resolve_pool_keys(self, pair_address: str) -> PoolKeys | None:
        return await pump_fetch_pool_keys(pair_address)

    def _create_message(
        self, pair_address: str, pool_keys: PoolKeys
    ) -> PairResolvedMessage:
        return PumpSwapPairResolvedMessage(pair_address, pool_keys)
