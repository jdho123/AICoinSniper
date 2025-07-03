import unittest
from msg_broker import Message, MessageBroker
from msg_types import MessageType
import time


class TestMessageBroker(unittest.TestCase):
    def setUp(self):
        self.broker = MessageBroker()

    def tearDown(self):
        self.broker.stop()

    def test_subscribe_and_publish(self):
        received = []

        def handler(msg):
            received.append(msg.payload)

        self.broker.subscribe(MessageType.TEST_MESSAGE, handler)
        self.broker.publish(Message(MessageType.TEST_MESSAGE, 123))
        time.sleep(0.05)  # Allow time for thread to process
        self.assertIn(123, received)

    def test_multiple_subscribers(self):
        received1 = []
        received2 = []
        self.broker.subscribe(
            MessageType.TEST_MESSAGE, lambda p: received1.append(p.payload)
        )
        self.broker.subscribe(
            MessageType.TEST_MESSAGE, lambda p: received2.append(p.payload)
        )
        self.broker.publish(Message(MessageType.TEST_MESSAGE, "bar"))
        time.sleep(0.05)
        self.assertIn("bar", received1)
        self.assertIn("bar", received2)

    def test_no_subscribers(self):
        # Should not raise even if no one subscribes
        self.broker.publish(Message(MessageType.TEST_MESSAGE, "payload"))
        time.sleep(0.05)
        # No assertion needed, just ensure no exception

    def test_callback_exception_handling(self):
        called = []

        def bad_handler(payload):
            called.append("bad")
            raise ValueError("fail!")

        def good_handler(payload):
            called.append("good")

        self.broker.subscribe(MessageType.TEST_MESSAGE, bad_handler)
        self.broker.subscribe(MessageType.TEST_MESSAGE, good_handler)
        self.broker.publish(Message(MessageType.TEST_MESSAGE, "x"))
        time.sleep(0.05)
        self.assertIn("bad", called)
        self.assertIn("good", called)

    def test_message_dataclass(self):
        m = Message(MessageType.TEST_MESSAGE, {"a": 1})
        self.assertEqual(m.m_type, MessageType.TEST_MESSAGE)
        self.assertEqual(m.payload, {"a": 1})


if __name__ == "__main__":
    unittest.main()
