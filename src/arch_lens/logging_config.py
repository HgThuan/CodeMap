"""Centralized logging configuration that strictly writes to sys.stderr.

MCP stdio servers require stdout to remain 100% reserved for JSON-RPC frames.
All internal diagnostics and warnings must be routed exclusively to stderr.
"""

from __future__ import annotations

import logging
import sys


def configure_stderr_logging(level: int = logging.WARNING) -> logging.Logger:
    """Configure root and `arch_lens` loggers to emit solely to `sys.stderr`."""
    root_logger = logging.getLogger()
    if not root_logger.handlers:
        logging.basicConfig(
            level=level,
            stream=sys.stderr,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%H:%M:%S",
        )
    else:
        for handler in root_logger.handlers:
            if isinstance(handler, logging.StreamHandler) and handler.stream is sys.stdout:
                handler.setStream(sys.stderr)

    logger = logging.getLogger("arch_lens")
    logger.setLevel(level)
    logger.propagate = False

    if not logger.handlers:
        handler = logging.StreamHandler(stream=sys.stderr)
        handler.setLevel(level)
        formatter = logging.Formatter(
            fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    else:
        for handler in logger.handlers:
            if isinstance(handler, logging.StreamHandler) and handler.stream is sys.stdout:
                handler.setStream(sys.stderr)
            handler.setLevel(level)

    return logger
