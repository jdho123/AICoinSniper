import unittest
from message import MessageType, LogMessage
from unittest.mock import MagicMock, patch
from pool_scanner import ProgramLogScanner
from dataclasses import dataclass


@dataclass
class TestLogMessage(LogMessage):
    m_type = MessageType.TEST_MESSAGE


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
        msg_cls = TestLogMessage
        self.scanner.add_search("foo", msg_cls)
        self.assertIn("foo", self.scanner._search_terms)
        self.assertEqual(self.scanner._search_terms["foo"], msg_cls)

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
        msg_cls = TestLogMessage
        self.scanner._search_terms = {"needle": msg_cls}
        signature = "sig123"
        logs = ["foo", "needle", "bar"]
        response = [MagicMock()]
        response[0].result.value.signature = signature
        response[0].result.value.logs = logs
        msg = TestLogMessage(signature=signature, logs=logs)
        self.scanner._process_log_response(response)
        self.mock_broker.publish.assert_called_with(msg)

    def test_process_log_response_no_match(self):
        msg_cls = TestLogMessage
        self.scanner._search_terms = {"needle": msg_cls}
        response = [MagicMock()]
        response[0].result.value.signature = "sig123"
        response[0].result.value.logs = ["foo", "bar"]
        self.scanner._process_log_response(response)
        self.mock_broker.publish.assert_not_called()


if __name__ == "__main__":
    unittest.main()
