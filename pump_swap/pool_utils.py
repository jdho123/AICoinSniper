from dataclasses import dataclass
from typing import List, Optional
from solders.pubkey import Pubkey  # type: ignore
from solders.rpc.responses import RpcKeyedAccount  # type: ignore
from solana.rpc.commitment import Processed
from solana.rpc.types import MemcmpOpts
from construct import Padding, Struct, Int8ul, Int16ul, Int64ul, Int64sl, Bytes
from config import client
from pump_swap.constants import PF_AMM
import base64

from functools import lru_cache

from logger import logger

POOL_LAYOUT = Struct(
    Padding(8),
    "pool_bump" / Int8ul,  # u8
    "index" / Int16ul,  # u16
    "creator" / Bytes(32),  # pubkey (32 bytes)
    "base_mint" / Bytes(32),  # pubkey (32 bytes)
    "quote_mint" / Bytes(32),  # pubkey (32 bytes)
    "lp_mint" / Bytes(32),  # pubkey (32 bytes)
    "pool_base_token_account" / Bytes(32),  # pubkey (32 bytes)
    "pool_quote_token_account" / Bytes(32),  # pubkey (32 bytes)
    "lp_supply" / Int64ul,  # u64
)

CREATE_POOL_EVENT_LAYOUT = Struct(
    Padding(8),
    "timestamp" / Int64sl,             # i64: signed 64-bit integer
    "index" / Int16ul,                 # u16: unsigned 16-bit integer
    "creator" / Bytes(32),             # pubkey: 32 bytes
    "base_mint" / Bytes(32),           # pubkey: 32 bytes
    "quote_mint" / Bytes(32),          # pubkey: 32 bytes
    "base_mint_decimals" / Int8ul,     # u8: unsigned 8-bit integer
    "quote_mint_decimals" / Int8ul,    # u8: unsigned 8-bit integer
    "base_amount_in" / Int64ul,        # u64: unsigned 64-bit integer
    "quote_amount_in" / Int64ul,       # u64: unsigned 64-bit integer
    "pool_base_amount" / Int64ul,      # u64: unsigned 64-bit integer
    "pool_quote_amount" / Int64ul,     # u64: unsigned 64-bit integer
    "minimum_liquidity" / Int64ul,     # u64: unsigned 64-bit integer
    "initial_liquidity" / Int64ul,     # u64: unsigned 64-bit integer
    "lp_token_amount_out" / Int64ul,   # u64: unsigned 64-bit integer
    "pool_bump" / Int8ul,              # u8: unsigned 8-bit integer
    "pool" / Bytes(32),                # pubkey: 32 bytes
    "lp_mint" / Bytes(32),             # pubkey: 32 bytes
    "user_base_token_account" / Bytes(32),   # pubkey: 32 bytes
    "user_quote_token_account" / Bytes(32)     # pubkey: 32 bytes
)

@dataclass
class PoolKeys:
    amm: Pubkey
    base_mint: Pubkey
    quote_mint: Pubkey
    pool_base_token_account: Pubkey
    pool_quote_token_account: Pubkey

@lru_cache(maxsize=100)
def fetch_pool_keys(pair_address: str):
    try:
        amm = Pubkey.from_string(pair_address)
        account_info = client.get_account_info_json_parsed(amm, commitment=Processed)
        amm_data = account_info.value.data
        decoded_data = POOL_LAYOUT.parse(amm_data)

        return PoolKeys(
            amm=amm,
            base_mint=Pubkey.from_bytes(decoded_data.base_mint),
            quote_mint=Pubkey.from_bytes(decoded_data.quote_mint),
            pool_base_token_account=Pubkey.from_bytes(decoded_data.pool_base_token_account),
            pool_quote_token_account=Pubkey.from_bytes(decoded_data.pool_quote_token_account)
        )
    except:
        return None

def get_pool_reserves(pool_keys: PoolKeys):
    try:
        
        base_vault = pool_keys.pool_base_token_account
        quote_vault = pool_keys.pool_quote_token_account # SOL
        
        mint = pool_keys.base_mint
        token_info = fetch_token_info(mint)
        token_decimal = token_info.data.parsed['info']['decimals']
        
        balances_response = client.get_multiple_accounts_json_parsed(
            [base_vault, quote_vault], 
            Processed
        )
        
        balances = balances_response.value

        base_account = balances[0]
        quote_account = balances[1]
        
        base_account_balance = int(base_account.data.parsed['info']['tokenAmount']['amount'])
        quote_account_balance = int(quote_account.data.parsed['info']['tokenAmount']['amount'])
        
        logger.info(f"Base Mint: {pool_keys.base_mint} | Quote Mint: {pool_keys.quote_mint}")
        logger.info(f"Base Reserve: {base_account_balance / 10**token_decimal} | Quote Reserve: {quote_account_balance / 1e9} | Token Decimal: {token_decimal}")
        
        if base_account_balance is None or quote_account_balance is None:
            return None, None, None
        
        return base_account_balance, quote_account_balance, token_decimal

    except Exception as e:
        print(f"Error occurred: {e}")
        return None, None, None

def fetch_pair_from_rpc(base_str: str) -> Optional[str]:
    quote_str: str = "So11111111111111111111111111111111111111112"
    filters: List[List[MemcmpOpts]] = [
        [MemcmpOpts(offset=43, bytes=base_str), MemcmpOpts(offset=75, bytes=quote_str)],
        [MemcmpOpts(offset=43, bytes=quote_str), MemcmpOpts(offset=75, bytes=base_str)]
    ]
    pools: List[RpcKeyedAccount] = []
    for f in filters:
        try:
            resp = client.get_program_accounts(PF_AMM, filters=f)
            pools.extend(resp.value)
        except Exception as e:
            print(f"Error fetching program accounts with filters {f}: {e}")
            continue

    if not pools:
        return None

    best_pool_addr: Optional[str] = None
    max_liquidity: int = 0

    for pool in pools:
        try:
            pool_data: bytes = pool.account.data
            base_token_account: Pubkey = Pubkey.from_bytes(pool_data[139:171])
            quote_token_account: Pubkey = Pubkey.from_bytes(pool_data[171:203])
        except Exception as e:
            print(f"Error processing pool {pool.pubkey}: {e}")
            continue

        try:
            base_resp = client.get_token_account_balance(base_token_account)
            quote_resp = client.get_token_account_balance(quote_token_account)
        except Exception as e:
            print(f"Error fetching token account balance: {e}")
            continue

        if base_resp.value is None or quote_resp.value is None:
            continue

        try:
            base_balance: int = int(base_resp.value.amount)
            quote_balance: int = int(quote_resp.value.amount)
        except Exception as e:
            print(f"Error converting token balances to int: {e}")
            continue

        liquidity: int = base_balance * quote_balance
        if liquidity > max_liquidity:
            max_liquidity = liquidity
            best_pool_addr = str(pool.pubkey)
    return best_pool_addr

def fetch_pair_address(signature, logs):
    for log_entry in logs:
        if "Program data: " in log_entry:
            program_data = str(log_entry).split("Program data: ")[1]
            break
    else:
        logger.error(f"Program data not found in logs for signature: {signature}")
        return False, None
      
    logger.info(f"Fetching pair address from program data: {program_data}")
    try:
        parsed_data = CREATE_POOL_EVENT_LAYOUT.parse(base64.b64decode(program_data))
        
        return True, str(Pubkey.from_bytes(parsed_data.pool)),
    except:
        logger.error(f"Failed to find pair address from program data: {program_data}")
        return False, None

@lru_cache(maxsize=100) 
def fetch_token_info(mint):
    return client.get_account_info_json_parsed(mint).value
