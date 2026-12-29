"""One log format for the API, the commands and the assistant."""

import logging

from metricmind.config import get_settings


def configure_logging() -> None:
    # Libraries only log warnings, because some of them log whole requests in detail.
    logging.basicConfig(
        level=logging.WARNING, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    for name in ("metricmind", "api"):
        logging.getLogger(name).setLevel(get_settings().log_level)
