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
from threading import Thread, Event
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
        self._event_loop = asyncio.new_event_loop()
        self._work_thread = Thread(target=self._start_event_loop, daemon=True)
        self._stop_evt = Event()

    def start(self):
        self._work_thread.start()
        asyncio.run_coroutine_threadsafe(self._log_scan_loop(), self._event_loop)

    def stop(self):
        self._stop_evt.set()

        # Cancel all pending tasks in the event loop
        def _cancel_all_tasks(loop):
            to_cancel = asyncio.all_tasks(loop)
            for task in to_cancel:
                task.cancel()
            if to_cancel:
                loop.run_until_complete(
                    asyncio.gather(*to_cancel, return_exceptions=True)
                )

        if self._event_loop.is_running():
            self._event_loop.call_soon_threadsafe(self._event_loop.stop)
        if self._work_thread.is_alive():
            self._work_thread.join()
        # After thread is joined, cancel all tasks and close the loop
        _cancel_all_tasks(self._event_loop)
        self._event_loop.close()

    def _start_event_loop(self):
        asyncio.set_event_loop(self._event_loop)
        self._event_loop.run_forever()

    async def _log_scan_loop(self):
        logger.info(f"Attempting to connect to websocket at '{RPC_WSS}'")

        while not self._stop_evt.is_set():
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

                    while not self._stop_evt.is_set():
                        response = await ws.recv()
                        if self._should_skip_response(response):
                            continue

                        self._process_log_response(response)

            except ConnectionClosedError:
                logger.error(
                    f"Connection to websocket at {RPC_WSS} closed. Attempting to reconnect"
                )
                await asyncio.sleep(1)
            except Exception as e:
                logger.error(f"Error in log scan loop: {e}")
                await asyncio.sleep(1)

    def _should_skip_response(self, response):
        try:
            err = response[0].result.value.err
            return bool(err)
        except (AttributeError, IndexError, KeyError):
            logger.warning("Malformed response received, skipping.")
            return True

    def _process_log_response(self, response):
        signature = response[0].result.value.signature
        logs = response[0].result.value.logs
        log_string = "".join(logs)
        if self.CREATION_INSTRUCTION in log_string:
            logger.info(
                f"Found '{self.CREATION_INSTRUCTION}' in log for signature '{signature}'"
            )

            msg = self._create_message(signature=signature, logs=logs)
            broker.publish(msg)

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
