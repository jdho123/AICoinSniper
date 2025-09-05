from message import (
    Message,
    PairResolvedMessage,
    RaydiumPairResolvedMessage,
    PumpSwapPairResolvedMessage,
)
from concurrent.futures import ProcessPoolExecutor, Future
from config import MAX_NUM_EXECUTOR_PROCESSES
from raydium.pool_utils import AmmV4PoolKeys
from pump_swap.pool_utils import PoolKeys
from abc import abstractmethod
from msg_broker import broker
from service import Service
from typing import Callable
import asyncio

from logger import logger


POOL_KEYS = AmmV4PoolKeys | PoolKeys


class TokenExecutor(Service):
    _process_pool: ProcessPoolExecutor = ProcessPoolExecutor(
        max_workers=MAX_NUM_EXECUTOR_PROCESSES
    )
    _slots = asyncio.BoundedSemaphore(MAX_NUM_EXECUTOR_PROCESSES)

    def __init__(self, process: Callable[[AmmV4PoolKeys | PoolKeys, str], Message]):
        self._process = process

        self._queue: asyncio.Queue[PairResolvedMessage] = asyncio.Queue()
        self._executor_task: asyncio.Task | None = None

        self._futures: set[Future] = set()

    async def start(self):
        if self._executor_task is None or self._executor_task.done():
            self._executor_task = asyncio.create_task(self._executor_loop())

        self._subscribe_handlers()

    async def stop(self):
        if self._executor_task:
            self._executor_task.cancel()
            try:
                await self._executor_task
            except asyncio.CancelledError:
                pass
            self._executor_task = None

        await asyncio.gather(
            *[asyncio.wrap_future(f) for f in self._futures], return_exceptions=True
        )

    async def enqueue(self, msg: PairResolvedMessage):
        await self._queue.put(msg)

    async def _executor_loop(self):
        while True:
            try:
                msg = await self._queue.get()
                await self._try_submit(msg.pool_keys, msg.pair_address)

            except Exception as e:
                logger.error(f"Error in executor loop: {e}")
                await asyncio.sleep(1)

    async def _try_submit(self, pool_keys: POOL_KEYS, pair_address: str) -> bool:
        try:
            logger.info(f"Attempting to submit task for pair address {pair_address}")
            await asyncio.wait_for(self._slots.acquire(), timeout=0.01)
        except asyncio.TimeoutError:
            logger.info(
                f"All executor slots are busy. Dropping task for pair address {pair_address}"
            )
            return False

        loop = asyncio.get_running_loop()
        future: Future = loop.run_in_executor(
            self._process_pool, self._process, pool_keys, pair_address
        )
        self._futures.add(future)

        logger.info(f"Submitted task for pair address {pair_address}")

        def _done_callback(future: Future):
            self._futures.discard(future)
            self._slots.release()

            try:
                output_msg = future.result()

                asyncio.create_task(broker.publish(output_msg))

                logger.info(f"Task completed for pair address {pair_address}")
            except Exception as e:
                logger.error(
                    f"Error in processing pool for pair address {pair_address}: {e}"
                )

        future.add_done_callback(_done_callback)
        return True

    @abstractmethod
    def _subscribe_handlers(self):
        pass


class RaydiumTokenExecutor(TokenExecutor):
    def _subscribe_handlers(self):
        broker.subscribe(RaydiumPairResolvedMessage, self.enqueue)


class PumpSwapTokenExecutor(TokenExecutor):
    def _subscribe_handlers(self):
        broker.subscribe(PumpSwapPairResolvedMessage, self.enqueue)
