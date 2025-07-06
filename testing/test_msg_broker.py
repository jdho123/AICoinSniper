import unittest
from message import Message, MessageType
from msg_broker import MessageBroker
from dataclasses import dataclass
import time


@dataclass
class TestMessage(Message):
    m_type = MessageType.TEST_MESSAGE
    payload: int


class TestMessageBroker(unittest.TestCase):
    def setUp(self):
        self.broker = MessageBroker()

    def tearDown(self):
        self.broker.stop()

    def test_subscribe_and_publish(self):
        received = []

        def handler(msg):
            received.append(msg)

        self.broker.subscribe(TestMessage, handler)
        msg = TestMessage(payload=123)
        self.broker.publish(msg)
        time.sleep(0.05)  # Allow time for thread to process
        self.assertIn(msg, received)

    def test_multiple_subscribers(self):
        received1 = []
        received2 = []
        self.broker.subscribe(TestMessage, lambda p: received1.append(p))
        self.broker.subscribe(TestMessage, lambda p: received2.append(p))
        msg = TestMessage(payload=123)
        self.broker.publish(msg)
        time.sleep(0.05)
        self.assertIn(msg, received1)
        self.assertIn(msg, received2)

    def test_no_subscribers(self):
        # Should not raise even if no one subscribes
        self.broker.publish(TestMessage(payload=123))
        time.sleep(0.05)
        # No assertion needed, just ensure no exception

    def test_callback_exception_handling(self):
        called = []

        def bad_handler(payload):
            called.append("bad")
            raise ValueError("fail!")

        def good_handler(payload):
            called.append("good")

        self.broker.subscribe(TestMessage, bad_handler)
        self.broker.subscribe(TestMessage, good_handler)
        self.broker.publish(TestMessage(payload=123))
        time.sleep(0.05)
        self.assertIn("bad", called)
        self.assertIn("good", called)


if __name__ == "__main__":
    unittest.main()
