import unittest
import asyncio
from message import Message, MessageType
from msg_broker import MessageBroker
from dataclasses import dataclass


@dataclass
class TestMessage(Message):
    m_type = MessageType.TEST_MESSAGE
    payload: int


class TestMessageBroker(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.broker = MessageBroker()
        await self.broker.start()

    async def asyncTearDown(self):
        await self.broker.stop()

    async def test_subscribe_and_publish(self):
        received = []

        def handler(msg):
            received.append(msg)

        self.broker.subscribe(TestMessage, handler)
        msg = TestMessage(payload=123)
        await self.broker.publish(msg)
        await asyncio.sleep(0.05)  # Allow time for async processing
        self.assertIn(msg, received)

    async def test_multiple_subscribers(self):
        received1 = []
        received2 = []
        self.broker.subscribe(TestMessage, lambda p: received1.append(p))
        self.broker.subscribe(TestMessage, lambda p: received2.append(p))
        msg = TestMessage(payload=123)
        await self.broker.publish(msg)
        await asyncio.sleep(0.05)
        self.assertIn(msg, received1)
        self.assertIn(msg, received2)

    async def test_no_subscribers(self):
        # Should not raise even if no one subscribes
        await self.broker.publish(TestMessage(payload=123))
        await asyncio.sleep(0.05)
        # No assertion needed, just ensure no exception

    async def test_callback_exception_handling(self):
        called = []

        def bad_handler(payload):
            called.append("bad")
            raise ValueError("fail!")

        def good_handler(payload):
            called.append("good")

        self.broker.subscribe(TestMessage, bad_handler)
        self.broker.subscribe(TestMessage, good_handler)
        await self.broker.publish(TestMessage(payload=123))
        await asyncio.sleep(0.05)
        self.assertIn("bad", called)
        self.assertIn("good", called)

    async def test_async_callback(self):
        received = []

        async def async_handler(msg):
            received.append(msg)

        self.broker.subscribe(TestMessage, async_handler)
        msg = TestMessage(payload=456)
        await self.broker.publish(msg)
        await asyncio.sleep(0.05)
        self.assertIn(msg, received)

    async def test_mixed_sync_and_async_callbacks(self):
        received_sync = []
        received_async = []

        def sync_handler(msg):
            received_sync.append(msg)

        async def async_handler(msg):
            received_async.append(msg)

        self.broker.subscribe(TestMessage, sync_handler)
        self.broker.subscribe(TestMessage, async_handler)
        msg = TestMessage(payload=789)
        await self.broker.publish(msg)
        await asyncio.sleep(0.05)
        self.assertIn(msg, received_sync)
        self.assertIn(msg, received_async)


if __name__ == "__main__":
    unittest.main()
