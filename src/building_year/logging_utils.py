"""Logging setup for the building_year package.

This module centralizes logger configuration so every submodule reports
progress and warnings through the same, consistently formatted stream. It
does not implement any remote-sensing logic; it only wires up Python's
standard :mod:`logging` module with a sensible default format
(timestamp, module name, level, message) and avoids adding duplicate
handlers when called multiple times (e.g. once per CLI invocation).
"""

from __future__ import annotations

import logging


def get_logger(name: str, level: int = logging.INFO) -> logging.Logger:
    """Create or retrieve a configured logger.

    Args:
        name: Dotted module name, typically ``__name__`` of the caller.
        level: Logging level threshold, e.g. ``logging.INFO``.

    Returns:
        A :class:`logging.Logger` instance with a single stream handler
        attached and the requested level set.
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.propagate = False
    return logger
