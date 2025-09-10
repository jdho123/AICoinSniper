from dataclasses import dataclass
from typing import List, Optional

from construct import Bytes, Int64sl, Int16ul, Int64ul, Int8ul, Padding, Struct

from solana.rpc.commitment import Processed
from solana.rpc.types import MemcmpOpts, TokenAccountOpts

from solders.pubkey import Pubkey
from solders.rpc.responses import RpcKeyedAccount

from pump_swap.constants import PF_AMM, TOKEN_PROGRAM_ID, WSOL
from config import client
import base64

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
    "coin_creator" / Bytes(32),  # pubkey (32 bytes)
)


CREATE_POOL_EVENT_LAYOUT = Struct(
    Padding(8),
    "timestamp" / Int64sl,  # i64: signed 64-bit integer
    "index" / Int16ul,  # u16: unsigned 16-bit integer
    "creator" / Bytes(32),  # pubkey: 32 bytes
    "base_mint" / Bytes(32),  # pubkey: 32 bytes
    "quote_mint" / Bytes(32),  # pubkey: 32 bytes
    "base_mint_decimals" / Int8ul,  # u8: unsigned 8-bit integer
    "quote_mint_decimals" / Int8ul,  # u8: unsigned 8-bit integer
    "base_amount_in" / Int64ul,  # u64: unsigned 64-bit integer
    "quote_amount_in" / Int64ul,  # u64: unsigned 64-bit integer
    "pool_base_amount" / Int64ul,  # u64: unsigned 64-bit integer
    "pool_quote_amount" / Int64ul,  # u64: unsigned 64-bit integer
    "minimum_liquidity" / Int64ul,  # u64: unsigned 64-bit integer
    "initial_liquidity" / Int64ul,  # u64: unsigned 64-bit integer
    "lp_token_amount_out" / Int64ul,  # u64: unsigned 64-bit integer
    "pool_bump" / Int8ul,  # u8: unsigned 8-bit integer
    "pool" / Bytes(32),  # pubkey: 32 bytes
    "lp_mint" / Bytes(32),  # pubkey: 32 bytes
    "user_base_token_account" / Bytes(32),  # pubkey: 32 bytes
    "user_quote_token_account" / Bytes(32),  # pubkey: 32 bytes
)


@dataclass
class PoolKeys:
    amm: Pubkey
    base_mint: Pubkey
    quote_mint: Pubkey
    pool_base_token_account: Pubkey
    pool_quote_token_account: Pubkey
    creator: Pubkey

    def __getstate__(self):
        return {
            "amm": str(self.amm),
            "base_mint": str(self.base_mint),
            "quote_mint": str(self.quote_mint),
            "pool_base_token_account": str(self.pool_base_token_account),
            "pool_quote_token_account": str(self.pool_quote_token_account),
            "creator": str(self.creator),
        }

    def __setstate__(self, state):
        self.amm = Pubkey.from_string(state["amm"])
        self.base_mint = Pubkey.from_string(state["base_mint"])
        self.quote_mint = Pubkey.from_string(state["quote_mint"])
        self.pool_base_token_account = Pubkey.from_string(
            state["pool_base_token_account"]
        )
        self.pool_quote_token_account = Pubkey.from_string(
            state["pool_quote_token_account"]
        )
        self.creator = Pubkey.from_string(state["creator"])


async def fetch_pool_keys(pair_address: str):
    try:
        amm = Pubkey.from_string(pair_address)
        account_info = await client.get_account_info_json_parsed(
            amm, commitment=Processed
        )
        amm_data = account_info.value.data
        decoded_data = POOL_LAYOUT.parse(amm_data)

        return PoolKeys(
            amm=amm,
            base_mint=Pubkey.from_bytes(decoded_data.base_mint),
            quote_mint=Pubkey.from_bytes(decoded_data.quote_mint),
            pool_base_token_account=Pubkey.from_bytes(
                decoded_data.pool_base_token_account
            ),
            pool_quote_token_account=Pubkey.from_bytes(
                decoded_data.pool_quote_token_account
            ),
            creator=Pubkey.from_bytes(decoded_data.coin_creator),
        )
    except:
        return None


async def get_pool_reserves(pool_keys: PoolKeys):
    try:

        base_vault = pool_keys.pool_base_token_account
        quote_vault = pool_keys.pool_quote_token_account  # SOL

        balances_response = await client.get_multiple_accounts_json_parsed(
            [base_vault, quote_vault], Processed
        )

        balances = balances_response.value

        base_account = balances[0]
        quote_account = balances[1]

        base_account_balance = int(
            base_account.data.parsed["info"]["tokenAmount"]["amount"]
        )
        quote_account_balance = int(
            quote_account.data.parsed["info"]["tokenAmount"]["amount"]
        )

        if base_account_balance is None or quote_account_balance is None:
            return None, None

        return base_account_balance, quote_account_balance

    except Exception as e:
        logger.error(f"Error occurred: {e}")
        return None, None


async def fetch_pair_from_rpc(base_str: str) -> Optional[str]:
    quote_str: str = "So11111111111111111111111111111111111111112"
    filters: List[List[MemcmpOpts]] = [
        [MemcmpOpts(offset=43, bytes=base_str), MemcmpOpts(offset=75, bytes=quote_str)],
        [MemcmpOpts(offset=43, bytes=quote_str), MemcmpOpts(offset=75, bytes=base_str)],
    ]
    pools: List[RpcKeyedAccount] = []
    for f in filters:
        try:
            resp = await client.get_program_accounts(PF_AMM, filters=f)
            pools.extend(resp.value)
        except Exception as e:
            logger.error(f"Error fetching program accounts with filters {f}: {e}")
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
            logger.error(f"Error processing pool {pool.pubkey}: {e}")
            continue

        try:
            base_resp = await client.get_token_account_balance(base_token_account)
            quote_resp = await client.get_token_account_balance(quote_token_account)
        except Exception as e:
            logger.error(f"Error fetching token account balance: {e}")
            continue

        if base_resp.value is None or quote_resp.value is None:
            continue

        try:
            base_balance: int = int(base_resp.value.amount)
            quote_balance: int = int(quote_resp.value.amount)
        except Exception as e:
            logger.error(f"Error converting token balances to int: {e}")
            continue

        liquidity: int = base_balance * quote_balance
        if liquidity > max_liquidity:
            max_liquidity = liquidity
            best_pool_addr = str(pool.pubkey)
    return best_pool_addr


def sol_for_tokens(
    quote_amount_in, pool_base_token_reserves, pool_quote_token_reserves
):
    base_amount_out = pool_base_token_reserves - (
        pool_base_token_reserves * pool_quote_token_reserves
    ) // (pool_quote_token_reserves + quote_amount_in)
    return int(base_amount_out)


def tokens_for_sol(base_amount_in, pool_base_token_reserves, pool_quote_token_reserves):
    quote_amount_out = pool_quote_token_reserves - (
        pool_base_token_reserves * pool_quote_token_reserves
    ) // (pool_base_token_reserves + base_amount_in)
    lp_fee = int(quote_amount_out * 0.002)
    protocol_fee = int(quote_amount_out * 0.0005)
    fees = lp_fee + protocol_fee
    return int(quote_amount_out - fees)


async def get_creator_vault_info(
    creator: Pubkey,
) -> tuple[Pubkey | None, Pubkey | None]:
    try:
        creator_vault_authority = Pubkey.find_program_address(
            [b"creator_vault", bytes(creator)], PF_AMM
        )[0]
        creator_vault_ata = (
            (
                await client.get_token_accounts_by_owner_json_parsed(
                    creator_vault_authority,
                    TokenAccountOpts(mint=WSOL, program_id=TOKEN_PROGRAM_ID),
                )
            )
            .value[0]
            .pubkey
        )
        return creator_vault_authority, creator_vault_ata
    except:
        return None, None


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

        return (
            True,
            str(Pubkey.from_bytes(parsed_data.pool)),
        )
    except:
        logger.error(f"Failed to find pair address from program data: {program_data}")
        return False, None
