from solders.rpc.config import RpcTransactionLogsFilterMentions  # type: ignore
from websockets.exceptions import ConnectionClosedError
from solana.rpc.websocket_api import connect
from solana.rpc.commitment import Finalized
from msg_broker import broker, Message
from threading import Thread, Event
from typing import TypedDict, List
from solders.pubkey import Pubkey  # type: ignore
from dataclasses import dataclass
from msg_types import MessageType
from config import RPC_WSS
import asyncio

from logger import logger


@dataclass
class LogPayload(TypedDict):
    signature: str
    logs: List[str]


@dataclass
class LogMessage:
    payload: LogPayload


class ProgramLogScanner:
    def __init__(self, program_id: Pubkey):
        self._program_id = program_id

        self._event_loop = asyncio.new_event_loop()
        self._work_thread = Thread(target=self._start_event_loop, daemon=True)
        self._stop_evt = Event()

        self._search_terms = {}

    def add_search(self, search: str, m_type: MessageType):
        self._search_terms[search] = m_type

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
                        f"Attemping to subscribe to logs for program '{self._program_id}'"
                    )
                    await ws.logs_subscribe(
                        filter_=RpcTransactionLogsFilterMentions(self._program_id),
                        commitment=Finalized,
                    )
                    logger.info(f"Subscribed to logs for program '{self._program_id}'")

                    await ws.recv()
                    logger.info(f"Listening for logs for program '{self._program_id}'")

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
        for search, m_type in self._search_terms.items():
            if search in log_string:
                logger.info(f"Found '{search}' in log for signature '{signature}'")

                payload = {"signature": signature, "logs": log_string}
                msg = Message(m_type=m_type, payload=payload)
                broker.publish(msg)
