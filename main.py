from token_executor import RaydiumTokenExecutor, PumpSwapTokenExecutor
from pair_resolver import RaydiumPairResolver, PumpSwapPairResolver
from pool_scanner import RaydiumPoolScanner, PumpSwapPoolScanner
from executor_processes.dummy import dummy_process
from msg_broker import broker
import asyncio


async def main():
    await broker.start()

    ray_scanner = RaydiumPoolScanner()
    pump_scanner = PumpSwapPoolScanner()

    await ray_scanner.start()
    await pump_scanner.start()

    ray_resolver = RaydiumPairResolver()
    pump_resolver = PumpSwapPairResolver()

    await ray_resolver.start()
    await pump_resolver.start()

    ray_executor = RaydiumTokenExecutor(dummy_process)
    pump_executor = PumpSwapTokenExecutor(dummy_process)

    await ray_executor.start()
    await pump_executor.start()

    try:
        while True:
            await asyncio.sleep(1)
    except (KeyboardInterrupt, asyncio.CancelledError):
        print("Shutting down...")
        await ray_scanner.stop()
        await pump_scanner.stop()

        await ray_resolver.stop()
        await pump_resolver.stop()

        await ray_executor.stop()
        await pump_executor.stop()

        await broker.stop()


if __name__ == "__main__":
    asyncio.run(main())
