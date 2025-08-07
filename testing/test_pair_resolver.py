import unittest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from pair_resolver import PairResolver, RaydiumPairResolver, PumpSwapPairResolver
from message import (
    RaydiumPoolCreatedMessage,
    PumpSwapPoolCreatedMessage,
    RaydiumPairResolvedMessage,
    PumpSwapPairResolvedMessage,
    PoolCreatedMessage,
)
from raydium.pool_utils import AmmV4PoolKeys
from pump_swap.pool_utils import PoolKeys
from dataclasses import dataclass


# Dummy pool keys for testing
@dataclass
class DummyAmmV4PoolKeys:
    amm_id: str = "dummy_amm_id"


@dataclass
class DummyPoolKeys:
    amm: str = "dummy_amm"


class DummyRaydiumPairResolver(RaydiumPairResolver):
    def __init__(self):
        super().__init__()
        self._subscribe_called = False

    def _subscribe_handlers(self):
        self._subscribe_called = True

    async def _resolve_pair_address(self, signature, logs):
        return "resolved_pair_address"

    async def _resolve_pool_keys(self, pair_address):
        return DummyAmmV4PoolKeys()

    def _create_message(self, pair_address, pool_keys):
        return RaydiumPairResolvedMessage(pair_address, pool_keys)


class DummyPumpSwapPairResolver(PumpSwapPairResolver):
    def __init__(self):
        super().__init__()
        self._subscribe_called = False

    def _subscribe_handlers(self):
        self._subscribe_called = True

    async def _resolve_pair_address(self, signature, logs):
        return "resolved_pair_address"

    async def _resolve_pool_keys(self, pair_address):
        return DummyPoolKeys()

    def _create_message(self, pair_address, pool_keys):
        return PumpSwapPairResolvedMessage(pair_address, pool_keys)


class TestPairResolver(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        patcher_broker = patch("pair_resolver.broker")
        self.mock_broker = patcher_broker.start()
        self.addCleanup(patcher_broker.stop)
        patcher_logger = patch("pair_resolver.logger")
        patcher_logger.start()
        self.addCleanup(patcher_logger.stop)

    async def test_start_and_stop(self):
        resolver = DummyRaydiumPairResolver()
        await resolver.start()
        self.assertTrue(resolver._subscribe_called)
        await resolver.stop()
        self.assertIsNone(resolver._resolver_task)

    async def test_enqueue_and_resolver_loop_success(self):
        resolver = DummyRaydiumPairResolver()
        await resolver.start()
        self.mock_broker.publish = AsyncMock()
        msg = RaydiumPoolCreatedMessage(signature="sig", logs=["log1"])
        await resolver.enqueue(msg)
        # Let the resolver loop process the message
        await asyncio.sleep(0.1)
        self.mock_broker.publish.assert_called()
        await resolver.stop()

    async def test_resolver_loop_pair_address_failure(self):
        class FailingPairResolver(DummyRaydiumPairResolver):
            async def _resolve_pair_address(self, signature, logs):
                return None

        resolver = FailingPairResolver()
        await resolver.start()
        msg = RaydiumPoolCreatedMessage(signature="sig", logs=["log1"])
        await resolver.enqueue(msg)
        await asyncio.sleep(0.1)
        # Should not publish if pair address fails
        self.mock_broker.publish.assert_not_called()
        await resolver.stop()

    async def test_resolver_loop_pool_keys_failure(self):
        class FailingPoolKeysResolver(DummyRaydiumPairResolver):
            async def _resolve_pool_keys(self, pair_address):
                return None

        resolver = FailingPoolKeysResolver()
        await resolver.start()
        msg = RaydiumPoolCreatedMessage(signature="sig", logs=["log1"])
        await resolver.enqueue(msg)
        await asyncio.sleep(0.1)
        self.mock_broker.publish.assert_not_called()
        await resolver.stop()

    async def test_resolver_loop_exception_handling(self):
        class ExceptionResolver(DummyRaydiumPairResolver):
            async def _resolve_pair_address(self, signature, logs):
                raise Exception("fail")

        resolver = ExceptionResolver()
        await resolver.start()
        msg = RaydiumPoolCreatedMessage(signature="sig", logs=["log1"])
        await resolver.enqueue(msg)
        await asyncio.sleep(0.1)
        # Should not publish if exception occurs
        self.mock_broker.publish.assert_not_called()
        await resolver.stop()

    async def test_pump_swap_pair_resolver(self):
        resolver = DummyPumpSwapPairResolver()
        await resolver.start()
        self.assertTrue(resolver._subscribe_called)
        self.mock_broker.publish = AsyncMock()
        msg = PumpSwapPoolCreatedMessage(signature="sig", logs=["log1"])
        await resolver.enqueue(msg)
        await asyncio.sleep(0.1)
        self.mock_broker.publish.assert_called()
        await resolver.stop()

    def test_abstract_methods_raise(self):
        class AbstractPairResolver(PairResolver):
            def _subscribe_handlers(self):
                pass

            async def _resolve_pair_address(self, signature, logs):
                pass

            async def _resolve_pool_keys(self, pair_address):
                pass

            def _create_message(self, pair_address, pool_keys):
                pass

        resolver = AbstractPairResolver()
        with self.assertRaises(TypeError):
            # Should not instantiate abstract class directly
            resolver = PairResolver()


if __name__ == "__main__":
    unittest.main()
