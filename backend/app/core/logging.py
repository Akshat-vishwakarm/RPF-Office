"""Structured application logging configuration."""

import logging
import sys


def configure_logging(debug: bool = False) -> None:
    """Configure root logger for structured administrative diagnostics."""
    level = logging.DEBUG if debug else logging.INFO
    logging.basicConfig(
        level=level,
        stream=sys.stdout,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    logging.getLogger("uvicorn.access").setLevel(logging.INFO)
