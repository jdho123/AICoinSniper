from message import (
    PoolCreatedMessage,
    RaydiumPoolCreatedMessage,
    PumpSwapPoolCreatedMessage,
)
from raydium.constants import RAYDIUM_AMM_V4, RAYDIUM_POOL_CREATION_INSTRUCTION
from pump_swap.constants import PF_AMM, PF_POOL_CREATION_INSTRUCTION
from solders.rpc.config import RpcTransactionLogsFilterMentions  # type: ignore
from websockets.exceptions import ConnectionClosedError
from solana.rpc.websocket_api import connect
from solana.rpc.commitment import Finalized
from solders.pubkey import Pubkey  # type: ignore
from typing import ClassVar, List
from abc import abstractmethod
from msg_broker import broker
from service import Service
from config import RPC_WSS
import asyncio

from logger import logger


class PoolScanner(Service):
    PROGRAM_ID: ClassVar[Pubkey]
    CREATION_INSTRUCTION: ClassVar[str]

    def __init__(self):
        self._log_scan_task: asyncio.Task | None = None

    async def start(self):
        if self._log_scan_task is None or self._log_scan_task.done():
            self._log_scan_task = asyncio.create_task(self._log_scan_loop())

    async def stop(self):
        if self._log_scan_task:
            self._log_scan_task.cancel()
            try:
                await self._log_scan_task
            except asyncio.CancelledError:
                pass
            self._log_scan_task = None

    async def _log_scan_loop(self):
        logger.info(f"Attempting to connect to websocket at '{RPC_WSS}'")

        while True:
            try:
                async with connect(RPC_WSS) as ws:
                    logger.info(f"Connected to websocket at '{RPC_WSS}'")
                    logger.info(
                        f"Attemping to subscribe to logs for program '{self.PROGRAM_ID}'"
                    )
                    await ws.logs_subscribe(
                        filter_=RpcTransactionLogsFilterMentions(self.PROGRAM_ID),
                        commitment=Finalized,
                    )
                    logger.info(f"Subscribed to logs for program '{self.PROGRAM_ID}'")

                    await ws.recv()
                    logger.info(f"Listening for logs for program '{self.PROGRAM_ID}'")

                    while True:
                        response = await ws.recv()
                        if self._should_skip_response(response):
                            continue

                        await self._process_log_response(response)

            except ConnectionClosedError:
                logger.error(
                    f"Connection to websocket at {RPC_WSS} closed. Attempting to reconnect"
                )
                await asyncio.sleep(1)
            except Exception as e:
                logger.error(f"Error in log scan loop: {e}")
                await asyncio.sleep(1)
            except asyncio.CancelledError:
                break

    def _should_skip_response(self, response):
        try:
            err = response[0].result.value.err
            return bool(err)
        except (AttributeError, IndexError, KeyError):
            logger.warning("Malformed response received, skipping.")
            return True

    async def _process_log_response(self, response):
        try:
            signature = response[0].result.value.signature
            logs = response[0].result.value.logs
            log_string = "".join(logs)
            if self.CREATION_INSTRUCTION in log_string:
                logger.info(
                    f"Found '{self.CREATION_INSTRUCTION}' in log for signature '{signature}'"
                )

                msg = self._create_message(signature=signature, logs=logs)
                await broker.publish(msg)
        except (AttributeError, IndexError, KeyError) as e:
            logger.warning(f"Malformed response in _process_log_response: {e}")
            return

    @abstractmethod
    def _create_message(self, signature: str, logs: List[str]) -> PoolCreatedMessage:
        pass


class RaydiumPoolScanner(PoolScanner):
    PROGRAM_ID = RAYDIUM_AMM_V4
    CREATION_INSTRUCTION = RAYDIUM_POOL_CREATION_INSTRUCTION

    def _create_message(self, signature: str, logs: List[str]) -> PoolCreatedMessage:
        return RaydiumPoolCreatedMessage(signature=signature, logs=logs)


class PumpSwapPoolScanner(PoolScanner):
    PROGRAM_ID = PF_AMM
    CREATION_INSTRUCTION = PF_POOL_CREATION_INSTRUCTION

    def _create_message(self, signature: str, logs: List[str]) -> PoolCreatedMessage:
        return PumpSwapPoolCreatedMessage(signature=signature, logs=logs)
