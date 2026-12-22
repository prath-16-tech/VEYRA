"""Structured logging configuration without leaking patient payloads."""

import logging
import sys


def configure_logging(level: str = "INFO") -> None:
    """Configure application logging cleanly and idempotently."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    root_logger = logging.getLogger("veyra.medical_intelligence")
    root_logger.setLevel(numeric_level)

    if not root_logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(numeric_level)
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
        handler.setFormatter(formatter)
        root_logger.addHandler(handler)
        root_logger.propagate = False


def get_logger(name: str) -> logging.Logger:
    """Get a namespaced logger under veyra.medical_intelligence."""
    return logging.getLogger(f"veyra.medical_intelligence.{name}")
