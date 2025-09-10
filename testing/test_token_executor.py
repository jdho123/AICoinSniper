import unittest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from token_executor import TokenExecutor, RaydiumTokenExecutor, PumpSwapTokenExecutor
from message import (
    RaydiumPairResolvedMessage,
    PumpSwapPairResolvedMessage,
    PairResolvedMessage,
    Message,
)
from raydium.pool_utils import AmmV4PoolKeys
from pump_swap.pool_utils import PoolKeys
from dataclasses import dataclass


# Dummy pool keys and message for testing
@dataclass
class DummyAmmV4PoolKeys:
    amm_id: str = "dummy_amm_id"


@dataclass
class DummyPoolKeys:
    amm: str = "dummy_amm"


@dataclass
class DummyPairResolvedMessage(PairResolvedMessage):
    pool_keys: object
    pair_address: str


class DummyTokenExecutor(TokenExecutor):
    def __init__(self):
        # Use a dummy process function
        super().__init__(process=self.dummy_process)
        self._subscribe_called = False

    def _subscribe_handlers(self):
        self._subscribe_called = True

    @staticmethod
    def dummy_process(pool_keys, pair_address):
        # Return a dummy message
        return Message()


class TestTokenExecutor(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        patcher_broker = patch("token_executor.broker")
        self.mock_broker = patcher_broker.start()
        self.addCleanup(patcher_broker.stop)
        patcher_logger = patch("token_executor.logger")
        patcher_logger.start()
        self.addCleanup(patcher_logger.stop)

    async def test_start_and_stop(self):
        executor = DummyTokenExecutor()
        await executor.start()
        self.assertTrue(executor._subscribe_called)
        await executor.stop()
        self.assertIsNone(executor._executor_task)

    async def test_enqueue_and_executor_loop_success(self):
        executor = DummyTokenExecutor()
        await executor.start()
        # Patch broker.publish to be async
        self.mock_broker.publish = AsyncMock()
        msg = DummyPairResolvedMessage(
            pool_keys=DummyAmmV4PoolKeys(), pair_address="addr"
        )
        await executor.enqueue(msg)
        await asyncio.sleep(0.1)
        await executor.stop()

    async def test_executor_loop_exception_handling(self):
        class ExceptionTokenExecutor(DummyTokenExecutor):
            async def _try_submit(self, pool_keys, pair_address):
                raise Exception("fail")

        executor = ExceptionTokenExecutor()
        await executor.start()
        msg = DummyPairResolvedMessage(
            pool_keys=DummyAmmV4PoolKeys(), pair_address="addr"
        )
        await executor.enqueue(msg)
        await asyncio.sleep(0.1)
        await executor.stop()

    async def test_try_submit_timeout(self):
        executor = DummyTokenExecutor()
        await executor.start()
        # Patch semaphore acquire to always timeout
        executor._slots.acquire = AsyncMock(side_effect=asyncio.TimeoutError)
        result = await executor._try_submit(DummyAmmV4PoolKeys(), "addr")
        self.assertFalse(result)
        await executor.stop()

    def test_abstract_methods_raise(self):
        class AbstractTokenExecutor(TokenExecutor):
            def _subscribe_handlers(self):
                pass

        with self.assertRaises(TypeError):
            TokenExecutor(lambda x, y: None)


class TestRaydiumAndPumpSwapTokenExecutor(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        patcher_broker = patch("token_executor.broker")
        self.mock_broker = patcher_broker.start()
        self.addCleanup(patcher_broker.stop)
        patcher_logger = patch("token_executor.logger")
        patcher_logger.start()
        self.addCleanup(patcher_logger.stop)

    async def test_raydium_token_executor_subscribe(self):
        executor = RaydiumTokenExecutor(lambda x, y: Message())
        with patch.object(self.mock_broker, "subscribe") as mock_subscribe:
            await executor.start()
            mock_subscribe.assert_called_with(
                RaydiumPairResolvedMessage, executor.enqueue
            )
        await executor.stop()

    async def test_pump_swap_token_executor_subscribe(self):
        executor = PumpSwapTokenExecutor(lambda x, y: Message())
        with patch.object(self.mock_broker, "subscribe") as mock_subscribe:
            await executor.start()
            mock_subscribe.assert_called_with(
                PumpSwapPairResolvedMessage, executor.enqueue
            )
        await executor.stop()


if __name__ == "__main__":
    unittest.main()
