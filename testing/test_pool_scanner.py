import unittest
from message import PoolCreatedMessage
from unittest.mock import MagicMock, patch
from pool_scanner import PoolScanner
from dataclasses import dataclass


# Dummy message for testing
@dataclass
class TestPoolCreatedMessage(PoolCreatedMessage):
    pass


# Concrete subclass for testing
class TestPoolScanner(PoolScanner):
    CREATION_INSTRUCTION = "needle"

    def _create_message(self, signature, logs):
        return TestPoolCreatedMessage(signature=signature, logs=logs)


class TestPoolScannerTests(unittest.TestCase):
    def setUp(self):
        # Patch broker.publish for all tests
        patcher = patch("pool_scanner.broker")
        self.mock_broker = patcher.start()
        self.addCleanup(patcher.stop)
        # Patch logger to silence output
        patcher_logger = patch("logger.logger")
        patcher_logger.start()
        self.addCleanup(patcher_logger.stop)
        # Use a dummy program_id (not used in test)
        self.scanner = TestPoolScanner()

    def tearDown(self):
        self.scanner.stop()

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

    def test_process_log_response_finds_creation_instruction(self):
        signature = "sig123"
        logs = ["foo", "needle", "bar"]
        response = [MagicMock()]
        response[0].result.value.signature = signature
        response[0].result.value.logs = logs
        msg = TestPoolCreatedMessage(signature=signature, logs=logs)
        self.scanner._process_log_response(response)
        self.mock_broker.publish.assert_called_with(msg)

    def test_process_log_response_no_match(self):
        response = [MagicMock()]
        response[0].result.value.signature = "sig123"
        response[0].result.value.logs = ["foo", "bar"]
        self.scanner._process_log_response(response)
        self.mock_broker.publish.assert_not_called()


if __name__ == "__main__":
    unittest.main()
