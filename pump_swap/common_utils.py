import json
import time

from solana.rpc.commitment import Confirmed, Processed
from solana.rpc.types import TokenAccountOpts

from solders.pubkey import Pubkey
from solders.signature import Signature

from config import client

from logger import logger


async def get_token_balance(pub_key: Pubkey, mint: Pubkey) -> float | None:
    response = await client.get_token_accounts_by_owner_json_parsed(
        pub_key, TokenAccountOpts(mint=mint), commitment=Processed
    )

    if response.value:
        accounts = response.value
        if accounts:
            token_amount = accounts[0].account.data.parsed["info"]["tokenAmount"][
                "amount"
            ]
            if token_amount:
                return int(token_amount)
    return None


async def confirm_txn(
    txn_sig: Signature, max_retries: int = 20, retry_interval: int = 3
) -> bool:
    retries = 1

    while retries < max_retries:
        try:
            txn_res = await client.get_transaction(
                txn_sig,
                encoding="json",
                commitment=Confirmed,
                max_supported_transaction_version=0,
            )

            txn_json = json.loads(txn_res.value.transaction.meta.to_json())

            if txn_json["err"] is None:
                logger.info("Transaction confirmed... try count:", retries)
                return True

            logger.error("Error: Transaction not confirmed. Retrying...")
            if txn_json["err"]:
                logger.error("Transaction failed.")
                return False
        except Exception:
            logger.info("Awaiting confirmation... try count:", retries)
            retries += 1
            time.sleep(retry_interval)

    logger.error("Max retries reached. Transaction confirmation failed.")
    return None
