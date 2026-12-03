"""Structured logging helpers for agent and tool execution."""

import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
        )
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


@contextmanager
def log_operation(logger: logging.Logger, operation: str, **fields: Any) -> Iterator[dict[str, Any]]:
    start = time.perf_counter()
    context: dict[str, Any] = {"operation": operation, **fields}
    logger.info("start %s", context)
    try:
        yield context
        context["duration_ms"] = round((time.perf_counter() - start) * 1000, 2)
        logger.info("ok %s", context)
    except Exception as exc:
        context["duration_ms"] = round((time.perf_counter() - start) * 1000, 2)
        context["error"] = str(exc)
        logger.exception("fail %s", context)
        raise
