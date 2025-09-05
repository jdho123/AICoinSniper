from raydium.pool_utils import AmmV4PoolKeys
from pump_swap.pool_utils import PoolKeys
from message import TestMessage
import time


def dummy_process(pool_keys: str, pair_address: str):

    print(f"Processing pair address {pair_address}")
    time.sleep(60)  # Simulate a time-consuming task
    print(f"Finished processing pair address {pair_address}")

    return TestMessage()  # Return a dummy message for testing
