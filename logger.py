from loguru import logger
import sys

logger.remove()
logger.add(sys.stdout, level="CRITICAL", format="{time:YYYY-MM-DD at HH:mm:ss} | {level} | {message}", enqueue=True)