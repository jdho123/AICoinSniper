import unittest
from msg_broker import Message, MessageBroker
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

        self.broker.subscribe("test", handler)
        self.broker.publish(Message("test", 123))
        time.sleep(0.05)  # Allow time for thread to process
        self.assertIn(123, received)

    def test_multiple_subscribers(self):
        received1 = []
        received2 = []
        self.broker.subscribe("foo", lambda p: received1.append(p.payload))
        self.broker.subscribe("foo", lambda p: received2.append(p.payload))
        self.broker.publish(Message("foo", "bar"))
        time.sleep(0.05)
        self.assertIn("bar", received1)
        self.assertIn("bar", received2)

    def test_no_subscribers(self):
        # Should not raise even if no one subscribes
        self.broker.publish(Message("none", "payload"))
        time.sleep(0.05)
        # No assertion needed, just ensure no exception

    def test_callback_exception_handling(self):
        called = []

        def bad_handler(payload):
            called.append("bad")
            raise ValueError("fail!")

        def good_handler(payload):
            called.append("good")

        self.broker.subscribe("err", bad_handler)
        self.broker.subscribe("err", good_handler)
        self.broker.publish(Message("err", "x"))
        time.sleep(0.05)
        self.assertIn("bad", called)
        self.assertIn("good", called)

    def test_message_dataclass(self):
        m = Message("type", {"a": 1})
        self.assertEqual(m.m_type, "type")
        self.assertEqual(m.payload, {"a": 1})


if __name__ == "__main__":
    unittest.main()
