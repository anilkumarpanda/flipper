"""Centralized logging configuration for FlipRadar."""

import json
import logging
import logging.handlers
import os
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone

# Context variables for request correlation
request_id_var: ContextVar[str] = ContextVar("request_id", default="-")
deal_url_var: ContextVar[str] = ContextVar("deal_url", default="-")


class StructuredFormatter(logging.Formatter):
    """JSON-line formatter with contextual fields for log files."""

    def format(self, record):
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "message": record.getMessage(),
            "request_id": request_id_var.get("-"),
            "deal_url": deal_url_var.get("-"),
        }
        if record.exc_info and record.exc_info[0]:
            log_entry["exception"] = self.formatException(record.exc_info)
        # Merge extra context fields
        for key in ("step", "duration_ms", "deal_id", "specs_found", "modifiers"):
            if hasattr(record, key):
                log_entry[key] = getattr(record, key)
        return json.dumps(log_entry)


def setup_logging():
    """Configure root logger with console + rotating file handlers."""
    log_dir = os.path.join(os.path.dirname(__file__), "logs")
    os.makedirs(log_dir, exist_ok=True)

    root = logging.getLogger()
    # Avoid adding handlers twice on reload
    if root.handlers:
        return
    root.setLevel(logging.DEBUG)

    # Console handler — human readable
    console = logging.StreamHandler()
    console.setLevel(logging.INFO)
    console.setFormatter(logging.Formatter(
        "%(asctime)s [%(levelname)-7s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    ))
    root.addHandler(console)

    # File handler — structured JSON, rotated at 5MB, keep 10 backups
    file_handler = logging.handlers.RotatingFileHandler(
        os.path.join(log_dir, "flipradar.log"),
        maxBytes=5 * 1024 * 1024,
        backupCount=10,
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(StructuredFormatter())
    root.addHandler(file_handler)

    # Suppress noisy third-party loggers
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
