"""Logging setup for the NexGuard API."""

import logging


def configure_logging(level: str) -> None:
    """Send "nexguard.*" logs to stderr without altering other libraries' loggers."""
    logger = logging.getLogger("nexguard")
    logger.setLevel(level)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        )
        logger.addHandler(handler)
