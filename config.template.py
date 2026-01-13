from solana.rpc.async_api import AsyncClient
from solders.keypair import Keypair  # type: ignore


PRIV_KEY = ""  # Wallet private key
RPC = ""  # RPC URL
RPC_WSS = ""  # RPC Websocket URL
UNIT_BUDGET = 150_000
UNIT_PRICE = 1_000_000
client = AsyncClient(RPC)
payer_keypair = Keypair.from_base58_string(PRIV_KEY)
MAX_NUM_EXECUTOR_PROCESSES = 9
DATASET_SERIES_LENGTH = 500
