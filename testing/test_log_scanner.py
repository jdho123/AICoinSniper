import unittest
from unittest.mock import MagicMock, patch

from log_scanner import ProgramLogScanner
from msg_broker import Message
from msg_types import MessageType


class DummyMessage:
    def __init__(self, m_type, payload):
        self.m_type = m_type
        self.payload = payload


class TestProgramLogScanner(unittest.TestCase):
    def setUp(self):
        # Patch broker.publish for all tests
        patcher = patch("log_scanner.broker")
        self.mock_broker = patcher.start()
        self.addCleanup(patcher.stop)
        # Patch logger to silence output
        patcher_logger = patch("log_scanner.logger")
        patcher_logger.start()
        self.addCleanup(patcher_logger.stop)
        # Use a dummy program_id
        self.scanner = ProgramLogScanner(program_id="dummy")

    def tearDown(self):
        self.scanner.stop()

    def test_add_search(self):
        msg = DummyMessage(MessageType.TEST_MESSAGE, "payload")
        self.scanner.add_search("foo", msg)
        self.assertIn("foo", self.scanner._search_terms)
        self.assertEqual(self.scanner._search_terms["foo"], msg)

    def test_should_skip_response_with_error(self):
        response = [MagicMock()]
        response[0].result.value.err = "some error"
        self.assertTrue(self.scanner._should_skip_response(response))

    def test_should_skip_response_without_error(self):
        response = [MagicMock()]
        response[0].result.value.err = None
        self.assertFalse(self.scanner._should_skip_response(response))

    def test_should_skip_response_malformed(self):
        # Missing attributes should cause skip
        response = [{}]
        self.assertTrue(self.scanner._should_skip_response(response))

    def test_process_log_response_finds_search(self):
        m_type = MessageType.TEST_MESSAGE
        self.scanner._search_terms = {"needle": m_type}
        response = [MagicMock()]
        response[0].result.value.signature = "sig123"
        response[0].result.value.logs = ["foo", "needle", "bar"]
        payload = {"signature": "sig123", "logs": "fooneedlebar"}
        msg = Message(m_type=m_type, payload=payload)
        self.scanner._process_log_response(response)
        self.mock_broker.publish.assert_called_with(msg)

    def test_process_log_response_no_match(self):
        msg = DummyMessage(MessageType.TEST_MESSAGE, "payload")
        self.scanner._search_terms = {"needle": msg}
        response = [MagicMock()]
        response[0].result.value.signature = "sig123"
        response[0].result.value.logs = ["foo", "bar"]
        self.scanner._process_log_response(response)
        self.mock_broker.publish.assert_not_called()


if __name__ == "__main__":
    unittest.main()
